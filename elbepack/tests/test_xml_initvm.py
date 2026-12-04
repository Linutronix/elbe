# ELBE - Debian Based Embedded Rootfilesystem Builder
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2020 Linutronix GmbH

import contextlib
import io
import pathlib

import pytest

from elbepack.main import run_elbe_subcommand
from elbepack.tests import parametrize_xml_test_files
from elbepack.tests.test_xml import BuildDriver, XmlBuildTests


here = pathlib.Path(__file__).parent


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


class TestInitvmBuild(XmlBuildTests):
    pass
