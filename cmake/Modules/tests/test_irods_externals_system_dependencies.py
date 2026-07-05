#!/usr/bin/env python3
"""Regression tests for Homebrew/system dependency mode in IrodsExternals.cmake."""

from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest


class IrodsExternalsSystemDependencyModeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(__file__).resolve().parents[3]
        cls.module_text = (cls.repo / "cmake" / "Modules" / "IrodsExternals.cmake").read_text()
        cls.top_level_text = (cls.repo / "CMakeLists.txt").read_text()
        cls.bootstrap_path = cls.repo / "packaging" / "homebrew" / "bootstrap-macos-dependencies.sh"

    def test_system_dependency_mode_option_is_declared(self):
        self.assertIn("IRODS_USE_SYSTEM_DEPENDENCIES", self.module_text + self.top_level_text)
        self.assertRegex(
            self.module_text + self.top_level_text,
            r"option\s*\(\s*IRODS_USE_SYSTEM_DEPENDENCIES\b",
            "Homebrew/system package migration requires a public IRODS_USE_SYSTEM_DEPENDENCIES option",
        )

    def test_system_dependency_mode_has_homebrew_or_system_resolution_path(self):
        self.assertRegex(
            self.module_text,
            r"find_path\s*\(|CMAKE_PREFIX_PATH|HOMEBREW_PREFIX|brew --prefix",
            "IrodsExternals.cmake must resolve dependency roots from CMAKE_PREFIX_PATH/Homebrew/system prefixes",
        )
        for dep in ["BOOST", "NANODBC", "JSONCONS"]:
            self.assertIn(dep, self.module_text)

    def test_system_dependency_mode_skips_irods_externals_package_dependencies(self):
        package_macro = self._macro_body("IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_PACKAGE_DEPENDENCIES_LIST")
        develop_macro = self._macro_body("IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_DEVELOP_DEPENDENCIES_LIST")
        for body in [package_macro, develop_macro]:
            self.assertIn("IRODS_USE_SYSTEM_DEPENDENCIES", body)
            self.assertRegex(
                body,
                r"if\s*\(\s*NOT\s+IRODS_USE_SYSTEM_DEPENDENCIES\s*\)",
                "externals package dependency appends must be guarded off in system dependency mode",
            )

    def test_homebrew_bootstrap_script_installs_required_packages_and_prints_versions(self):
        self.assertTrue(self.bootstrap_path.exists(), "Homebrew migration should include a macOS dependency bootstrap script")
        text = self.bootstrap_path.read_text()
        self.assertIn("brew install", text)
        self.assertIn("brew list --versions", text)
        for package in [
            "cmake",
            "ninja",
            "boost",
            "openssl@3",
            "curl",
            "libarchive",
            "fmt",
            "spdlog",
            "nlohmann-json",
            "unixodbc",
            "nanodbc",
            "jsoncons",
            "python@3",
            "libpq",
        ]:
            self.assertIn(package, text)

    def test_cmake_script_resolves_fake_homebrew_prefix_without_externals_package_dependencies(self):
        with tempfile.TemporaryDirectory(prefix="irods-cmake-homebrew-") as td:
            root = Path(td)
            prefix = root / "homebrew"
            for header in [
                prefix / "include" / "boost" / "version.hpp",
                prefix / "include" / "nanodbc" / "nanodbc.h",
                prefix / "include" / "jsoncons" / "json.hpp",
            ]:
                header.parent.mkdir(parents=True, exist_ok=True)
                header.write_text("// test header\n")

            script = root / "check-system-dependencies.cmake"
            script.write_text(textwrap.dedent(f"""
                cmake_minimum_required(VERSION 3.12)
                list(INSERT CMAKE_MODULE_PATH 0 "{self.repo / 'cmake' / 'Modules'}")
                set(IRODS_USE_SYSTEM_DEPENDENCIES ON)
                set(CMAKE_PREFIX_PATH "{prefix}")
                include(IrodsExternals)

                IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_PACKAGE_DEPENDENCIES_LIST(BOOST boost1.81.0-2)
                IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_PACKAGE_DEPENDENCIES_LIST(NANODBC nanodbc2.13.0-3)
                IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_DEVELOP_DEPENDENCIES_LIST(JSONCONS jsoncons0.178.0-0)

                foreach(dep IN ITEMS BOOST NANODBC JSONCONS)
                  if (NOT IRODS_EXTERNALS_FULLPATH_${{dep}} STREQUAL "{prefix}")
                    message(FATAL_ERROR "${{dep}} resolved to '${{IRODS_EXTERNALS_FULLPATH_${{dep}}}}', expected '{prefix}'")
                  endif()
                endforeach()

                foreach(pkg IN LISTS IRODS_PACKAGE_DEPENDENCIES_LIST IRODS_DEVELOP_DEPENDENCIES_LIST)
                  if (pkg MATCHES "^irods-externals-")
                    message(FATAL_ERROR "System dependency mode leaked externals package dependency '${{pkg}}'")
                  endif()
                endforeach()
            """))

            subprocess.run(["cmake", "-P", str(script)], check=True, cwd=self.repo)

    def test_cmake_script_keeps_irods_externals_package_dependencies_in_default_mode(self):
        with tempfile.TemporaryDirectory(prefix="irods-cmake-externals-") as td:
            root = Path(td)
            externals_root = root / "irods-externals"
            for subdir in ["boost1.81.0-2", "nanodbc2.13.0-3", "jsoncons0.178.0-0"]:
                (externals_root / subdir).mkdir(parents=True, exist_ok=True)

            script = root / "check-default-dependencies.cmake"
            script.write_text(textwrap.dedent(f"""
                cmake_minimum_required(VERSION 3.12)
                list(INSERT CMAKE_MODULE_PATH 0 "{self.repo / 'cmake' / 'Modules'}")
                set(IRODS_EXTERNALS_PACKAGE_ROOT "{externals_root}")
                include(IrodsExternals)

                IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_PACKAGE_DEPENDENCIES_LIST(BOOST boost1.81.0-2)
                IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_PACKAGE_DEPENDENCIES_LIST(NANODBC nanodbc2.13.0-3)
                IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_DEVELOP_DEPENDENCIES_LIST(JSONCONS jsoncons0.178.0-0)

                foreach(pkg IN ITEMS irods-externals-boost1.81.0-2 irods-externals-nanodbc2.13.0-3)
                  if (NOT pkg IN_LIST IRODS_PACKAGE_DEPENDENCIES_LIST)
                    message(FATAL_ERROR "Expected package dependency '${{pkg}}' in default externals mode")
                  endif()
                endforeach()

                if (NOT "irods-externals-jsoncons0.178.0-0" IN_LIST IRODS_DEVELOP_DEPENDENCIES_LIST)
                  message(FATAL_ERROR "Expected jsoncons develop dependency in default externals mode")
                endif()
            """))

            subprocess.run(["cmake", "-P", str(script)], check=True, cwd=self.repo)

    def _macro_body(self, name):
        match = re.search(rf"macro\s*\(\s*{re.escape(name)}\b.*?\n(.*?)\nendmacro\s*\(\s*\)", self.module_text, re.S)
        if match is None:
            self.fail(f"macro {name} not found")
        return match.group(1)


if __name__ == "__main__":
    unittest.main()
