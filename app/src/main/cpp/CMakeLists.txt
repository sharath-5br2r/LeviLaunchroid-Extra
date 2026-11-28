cmake_minimum_required(VERSION 3.22)
project(levi LANGUAGES C CXX ASM)

set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING "Build type" FORCE)
set(BUILD_SHARED_LIBS ON CACHE BOOL "Build shared libraries" FORCE)

if(ANDROID)
    set(CMAKE_POSITION_INDEPENDENT_CODE ON)
    add_link_options("-Wl,-z,max-page-size=16384")
endif()

add_subdirectory(preloader)
add_subdirectory(memoryeditor)
add_subdirectory(libHttpClient/Build/libHttpClient.Android)
add_subdirectory(worldtools)

if(CMAKE_ANDROID_ARCH_ABI STREQUAL "x86" OR CMAKE_ANDROID_ARCH_ABI STREQUAL "x86_64")
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    if(CMAKE_ANDROID_ARCH_ABI STREQUAL "x86_64")
        set(_maesdk_ref "${CMAKE_CURRENT_SOURCE_DIR}/../jniLibs/arm64-v8a/libmaesdk.so")
        set(_maesdk_arch "x86_64")
    else()
        set(_maesdk_ref "${CMAKE_CURRENT_SOURCE_DIR}/../jniLibs/armeabi-v7a/libmaesdk.so")
        set(_maesdk_arch "x86")
    endif()
    set(_maesdk_stub "${CMAKE_CURRENT_BINARY_DIR}/maesdk_stub_${_maesdk_arch}.S")
    add_custom_command(
        OUTPUT "${_maesdk_stub}"
        COMMAND "${Python3_EXECUTABLE}"
            "${CMAKE_CURRENT_SOURCE_DIR}/../../../../scripts/generate_maesdk_stub.py"
            "${_maesdk_ref}"
            "${_maesdk_stub}"
            --arch "${_maesdk_arch}"
        DEPENDS
            "${CMAKE_CURRENT_SOURCE_DIR}/../../../../scripts/generate_maesdk_stub.py"
            "${_maesdk_ref}"
        COMMENT "Generating no-op maesdk stub for ${CMAKE_ANDROID_ARCH_ABI}"
        VERBATIM
    )
    add_library(maesdk SHARED "${_maesdk_stub}")
    set_target_properties(maesdk PROPERTIES LINKER_LANGUAGE C)
    target_link_options(maesdk PRIVATE -nostdlib -Wl,-z,max-page-size=16384)
endif()
