# ELBE - Debian Based Embedded Rootfilesystem Builder
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Linutronix GmbH

import contextlib
import os
import shutil

import pytest

from elbepack.rootcheck import xml_needs_rootful
from elbepack.tests.test_xml import BuildDriver
from elbepack.treeutils import etree


def needs_rootful(xml_path):
    if xml_path.suffix == '.iso':
        # rebuild-from-iso: elbe build installs the packages from the iso,
        # which it loop-mounts for that.
        return True

    return bool(xml_needs_rootful(etree(xml_path)))


def is_root():
    return os.geteuid() == 0


class ElbeBuildCommandDriver(BuildDriver):
    def run_build(self, workdir, xml_file, build_args, base_image, rootful):
        raise NotImplementedError

    @contextlib.contextmanager
    def build(self, xml_file, build_dir, build_args, base_image):
        rootful = needs_rootful(xml_file)
        if rootful and not is_root():
            pytest.skip(
                'XML file requires root privileges. Rerun as root (e.g. `sudo pytest ...`)'
            )

        base_image_name = None
        if base_image:
            build_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy(base_image, build_dir)
            base_image_name = base_image.name

        self.run_build(build_dir, xml_file, build_args, base_image_name, rootful)

        yield build_dir / 'build'

    def rebuild(self, iso_path, build_dir):
        shutil.copy(iso_path, build_dir)
        return super().rebuild(build_dir / iso_path.name, build_dir)
