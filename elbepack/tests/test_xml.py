# ELBE - Debian Based Embedded Rootfilesystem Builder
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2020 Linutronix GmbH


import contextlib
import pathlib

import pytest

from elbepack.main import run_elbe_subcommand
from elbepack.tests import xml_test_files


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


class XmlBuildTests:
    @pytest.fixture(scope='module', params=xml_test_files('simple'), ids=lambda f: f.name)
    def simple_build(self, request, tmp_path_factory, build_driver):
        workdir = tmp_path_factory.mktemp('build_dir')
        with build_driver.submit(request.param, workdir, build_sdk=True) as build_dir:
            yield build_dir

    @pytest.mark.slow
    @pytest.mark.parametrize('check_build', ('schema', 'cdrom', 'img', 'sdk'))
    def test_simple_build(self, simple_build, check_build):
        run_elbe_subcommand(['check-build', check_build, simple_build])

    @pytest.mark.slow
    def test_rebuild(self, build_driver, simple_build, tmp_path_factory):
        build_dir = tmp_path_factory.mktemp('build_dir')
        with build_driver.rebuild(simple_build / 'bin-cdrom.iso', build_dir):
            pass

    @pytest.mark.slow
    def test_check_updates(self, simple_build):
        run_elbe_subcommand(['check_updates', simple_build / 'source.xml'])

    @pytest.mark.slow
    def test_base_extended_build(self, simple_build, build_driver, tmp_path):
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
