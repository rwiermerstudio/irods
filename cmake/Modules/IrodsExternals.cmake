#[=======================================================================[.rst:
IrodsExternals
--------------


#]=======================================================================]

include_guard(GLOBAL)

if (POLICY CMP0077)
  cmake_policy(SET CMP0077 NEW)
endif()

option(IRODS_USE_SYSTEM_DEPENDENCIES "Use system/Homebrew dependencies instead of iRODS externals packages." OFF)

function(IRODS_FUNCTION_RESOLVE_SYSTEM_DEPENDENCY_ROOT VAR HEADER_SUBPATH)
  if (IS_DIRECTORY "${IRODS_EXTERNALS_FULLPATH_${VAR}}")
    set(__dependency_root "${IRODS_EXTERNALS_FULLPATH_${VAR}}")
    message(STATUS "Using user-specified value for IRODS_EXTERNALS_FULLPATH_${VAR}: ${__dependency_root}")
  else()
    set(__dependency_search_roots ${CMAKE_PREFIX_PATH})
    if (DEFINED ENV{HOMEBREW_PREFIX})
      list(APPEND __dependency_search_roots "$ENV{HOMEBREW_PREFIX}")
    endif()
    list(APPEND __dependency_search_roots /opt/homebrew /usr/local /usr)
    list(REMOVE_DUPLICATES __dependency_search_roots)

    find_path(
      __dependency_include_dir
      NAMES "${HEADER_SUBPATH}"
      PATHS ${__dependency_search_roots}
      PATH_SUFFIXES include
      NO_DEFAULT_PATH)
    if (NOT __dependency_include_dir)
      find_path(__dependency_include_dir NAMES "${HEADER_SUBPATH}")
    endif()
    if (NOT __dependency_include_dir)
      message(FATAL_ERROR "${VAR} not found in CMAKE_PREFIX_PATH, HOMEBREW_PREFIX, Homebrew prefixes, or system prefixes. Set IRODS_EXTERNALS_FULLPATH_${VAR} to the package prefix or disable IRODS_USE_SYSTEM_DEPENDENCIES.")
    endif()

    get_filename_component(__dependency_root "${__dependency_include_dir}" DIRECTORY)
    message(STATUS "Using system/Homebrew dependency ${VAR} from '${__dependency_root}'.")
  endif()

  set(IRODS_EXTERNALS_FULLPATH_${VAR} "${__dependency_root}" CACHE PATH "System/Homebrew prefix for ${VAR}." FORCE)
endfunction()

function(IRODS_FUNCTION_DEPENDENCY_HEADER_FOR_EXTERNAL VAR OUT_VAR)
  if (VAR STREQUAL "BOOST")
    set(__header "boost/version.hpp")
  elseif (VAR STREQUAL "NANODBC")
    set(__header "nanodbc/nanodbc.h")
  elseif (VAR STREQUAL "JSONCONS")
    set(__header "jsoncons/json.hpp")
  else()
    message(FATAL_ERROR "No system/Homebrew dependency header mapping for ${VAR}")
  endif()
  set(${OUT_VAR} "${__header}" PARENT_SCOPE)
endfunction()

if (NOT IRODS_USE_SYSTEM_DEPENDENCIES AND NOT IRODS_EXTERNALS_PACKAGE_ROOT)
  set(IRODS_EXTERNALS_PACKAGE_ROOT "/opt/irods-externals" CACHE STRING "Choose the location of iRODS external packages." FORCE)
  message(STATUS "Setting unspecified IRODS_EXTERNALS_PACKAGE_ROOT to '${IRODS_EXTERNALS_PACKAGE_ROOT}'. This is the correct setting for normal builds.")
endif()

macro(IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH VAR DEPENDENCY_SUBDIRECTORY)
  if (IRODS_USE_SYSTEM_DEPENDENCIES)
    IRODS_FUNCTION_DEPENDENCY_HEADER_FOR_EXTERNAL(${VAR} __dependency_header)
    IRODS_FUNCTION_RESOLVE_SYSTEM_DEPENDENCY_ROOT(${VAR} "${__dependency_header}")
    unset(__dependency_header)
  elseif (IS_DIRECTORY ${IRODS_EXTERNALS_FULLPATH_${VAR}})
    message(STATUS "Using user-specified value for IRODS_EXTERNALS_FULLPATH_${VAR}: ${IRODS_EXTERNALS_FULLPATH_${VAR}}")
  else()
    if (NOT IS_DIRECTORY ${IRODS_EXTERNALS_PACKAGE_ROOT}/${DEPENDENCY_SUBDIRECTORY})
      message(FATAL_ERROR "${VAR} not found at ${IRODS_EXTERNALS_PACKAGE_ROOT}/${DEPENDENCY_SUBDIRECTORY}")
    endif()
    set(IRODS_EXTERNALS_FULLPATH_${VAR} ${IRODS_EXTERNALS_PACKAGE_ROOT}/${DEPENDENCY_SUBDIRECTORY})
  endif()
endmacro()

macro(IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_PACKAGE_DEPENDENCIES_LIST VAR DEPENDENCY_SUBDIRECTORY)
  IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH(${VAR} ${DEPENDENCY_SUBDIRECTORY})
  if (NOT IRODS_USE_SYSTEM_DEPENDENCIES)
    set(__externals_package_name "irods-externals-${DEPENDENCY_SUBDIRECTORY}")
    if (NOT __externals_package_name IN_LIST IRODS_PACKAGE_DEPENDENCIES_LIST)
      list(APPEND IRODS_PACKAGE_DEPENDENCIES_LIST "${__externals_package_name}")
    endif()
    unset(__externals_package_name)
  endif()
endmacro()

macro(IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH_ADD_TO_IRODS_DEVELOP_DEPENDENCIES_LIST DEPENDENCY_NAME DEPENDENCY_SUBDIRECTORY)
  IRODS_MACRO_CHECK_DEPENDENCY_SET_FULLPATH(${DEPENDENCY_NAME} ${DEPENDENCY_SUBDIRECTORY})
  if (NOT IRODS_USE_SYSTEM_DEPENDENCIES)
    set(__externals_package_name "irods-externals-${DEPENDENCY_SUBDIRECTORY}")
    if (NOT __externals_package_name IN_LIST IRODS_DEVELOP_DEPENDENCIES_LIST)
      list(APPEND IRODS_DEVELOP_DEPENDENCIES_LIST irods-externals-${DEPENDENCY_SUBDIRECTORY})
    endif()
    unset(__externals_package_name)
  endif()
endmacro()
