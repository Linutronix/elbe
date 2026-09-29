# ELBE - Debian Based Embedded Rootfilesystem Builder
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2020 Linutronix GmbH

import contextlib
import io
import pathlib

import pytest

from elbepack.main import run_elbe_subcommand
from elbepack.tests import parametrize_xml_test_files, xml_test_files


here = pathlib.Path(__file__).parent


class BuildDriver:
    @contextlib.contextmanager
    def build(self, xml_file, build_dir, build_args, base_image):
        """Context manager yielding the build output directory; cleans up on exit."""
        raise NotImplementedError

    def submit(
        self, xml_file, build_dir, *,
        build_sdk=False, skip_cdrom=False, base_image=None,
    ):
        build_args = []
        if build_sdk:
            build_args.append('--build-sdk')
        if skip_cdrom:
            build_args += ['--skip-build-bin', '--skip-build-sources']

        return self._build_and_check(xml_file, build_dir, build_args, base_image)

    def rebuild(self, iso_path, build_dir):
        return self._build_and_check(iso_path, build_dir, ['--skip-build-sources'])

    def _build_and_check(self, xml_file, build_dir, build_args, base_image=None):
        return self.build(xml_file, build_dir, build_args, base_image)


@contextlib.contextmanager
def _deleting_project(uuid):
    try:
        yield
    finally:
        with contextlib.suppress(Exception):
            run_elbe_subcommand(['control', 'del_project', uuid])


class _InitvmDriver(BuildDriver):
    def __init__(self, directory, qemu_arg):
        self._directory = directory
        self._qemu_arg = qemu_arg

    def command(self, subcmd, *args):
        run_elbe_subcommand(
            ['initvm', subcmd, '--directory', self._directory, *self._qemu_arg, *args])

    def destroy(self):
        with contextlib.suppress(Exception):
            self.command('stop')
        with contextlib.suppress(Exception):
            self.command('destroy')

    @contextlib.contextmanager
    def build(self, xml_file, build_dir, build_args, base_image):
        prj = build_dir / 'uuid.prj'

        args = ['--output', build_dir, '--keep-files', '--writeproject', prj, *build_args]
        if base_image:
            args += ['--base-image', base_image]

        self.command('submit', xml_file, *args)

        uuid = prj.read_text()

        with _deleting_project(uuid):
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                run_elbe_subcommand(['control', 'list_projects'])

            if uuid not in stdout.getvalue():
                raise RuntimeError('Project was not created')

            yield build_dir


@pytest.fixture(scope='module')
def build_driver(tmp_path_factory, request):
    initvm_dir = tmp_path_factory.mktemp('initvm-') / 'initvm'
    use_initvm = request.config.getoption('--elbe-use-initvm')

    if use_initvm in {'libvirt', 'existing'}:
        qemu_arg = []
    elif use_initvm == 'qemu':
        qemu_arg = ['--qemu']
    else:
        raise ValueError(use_initvm)

    vm = _InitvmDriver(initvm_dir, qemu_arg)

    if use_initvm == 'existing':
        yield vm
        return

    try:
        vm.command('create', '--fail-on-warning')
    except Exception as e:
        # If the fixture setup fails, pytest will try to create the fixture for
        # each test. This is very slow and unlikely to work, so remember the failure.
        vm.destroy()
        request.raiseerror(f'initvm setup failed: {e!r}')
    else:
        try:
            yield vm
        finally:
            vm.destroy()


@pytest.fixture(scope='module', params=xml_test_files('simple'), ids=lambda f: f.name)
def simple_build(request, tmp_path_factory, build_driver):
    workdir = tmp_path_factory.mktemp('build_dir')
    with build_driver.submit(request.param, workdir, build_sdk=True) as build_dir:
        yield build_dir


@pytest.mark.slow
@pytest.mark.parametrize('check_build', ('schema', 'cdrom', 'img', 'sdk'))
def test_simple_build(simple_build, check_build):
    run_elbe_subcommand(['check-build', check_build, simple_build])


@pytest.mark.slow
def test_rebuild(build_driver, simple_build, tmp_path_factory):
    build_dir = tmp_path_factory.mktemp('build_dir')
    with build_driver.rebuild(simple_build / 'bin-cdrom.iso', build_dir):
        pass


@pytest.mark.slow
def test_check_updates(simple_build):
    run_elbe_subcommand(['check_updates', simple_build / 'source.xml'])


def _prjrepo_list_packages(uuid):
    with contextlib.redirect_stdout(io.StringIO()) as stdout:
        run_elbe_subcommand(['prjrepo', 'list_packages', uuid])

        return stdout.getvalue()


@pytest.mark.slow
@parametrize_xml_test_files('xml', 'pbuilder')
def test_pbuilder_build(build_driver, xml, tmp_path):
    build_dir = tmp_path
    prj = build_dir / 'uuid.prj'

    run_elbe_subcommand(['pbuilder', 'create', '--xmlfile', xml, '--writeproject', prj])

    uuid = prj.read_text()

    with _deleting_project(uuid):
        # Not necessary, to test the command.
        run_elbe_subcommand(['pbuilder', 'update', '--project', uuid])
        run_elbe_subcommand(['control', 'wait_busy', uuid])

        assert _prjrepo_list_packages(uuid) == ''

        for package in ['libhelloworld', 'helloworld']:
            run_elbe_subcommand(['pbuilder', 'build', '--project', uuid,
                                 '--source', xml.parent / 'pbuilder-fixtures' / package,
                                 '--output', build_dir.joinpath('out')])

        assert _prjrepo_list_packages(uuid) == (
            'helloworld-dbgsym_1.0_amd64.deb\n'
            'helloworld_1.0_amd64.deb\n'
            'libhelloworld-dev_1.0_amd64.deb\n'
            'libhelloworld1-dbgsym_1.0_amd64.deb\n'
            'libhelloworld1_1.0_amd64.deb\n'
        )

        run_elbe_subcommand(['prjrepo', 'upload_pkg', uuid, here / 'equivs-dummy_1.0_all.deb'])

        assert _prjrepo_list_packages(uuid) == (
            'equivs-dummy_1.0_all.deb\n'
            'helloworld-dbgsym_1.0_amd64.deb\n'
            'helloworld_1.0_amd64.deb\n'
            'libhelloworld-dev_1.0_amd64.deb\n'
            'libhelloworld1-dbgsym_1.0_amd64.deb\n'
            'libhelloworld1_1.0_amd64.deb\n'
        )


@pytest.mark.slow
def test_base_extended_build(simple_build, build_driver, tmp_path):
    tests_dir = pathlib.Path('tests') / 'base-extended' / 'simple-validation'
    extended_xml_path = tests_dir / 'image-extended.xml'
    base_build_image = simple_build / 'base-rootfs.tgz'
    extended_build = tmp_path / 'extended-build'

    if not base_build_image.exists():
        pytest.skip('No base image tarball was produced')

    extended_build.mkdir()
    with build_driver.submit(
        extended_xml_path.absolute(), extended_build,
        skip_cdrom=True, base_image=base_build_image,
    ) as build_dir:
        run_elbe_subcommand(['check-build', 'img', build_dir])
