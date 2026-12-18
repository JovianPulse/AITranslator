cmake_minimum_required(VERSION 3.22)
project(whisper_jni)

# whisper.cpp 原始碼預期位於 app/src/main/cpp/whisper.cpp
# （v1.7.5；workflow 或本機 clone 取得，見 README。v1.7.5 起
#   vulkan-shaders-gen 以 host toolchain 建置，Android 交叉編譯才可行）
set(WHISPER_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(WHISPER_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(WHISPER_BUILD_SERVER OFF CACHE BOOL "" FORCE)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(GGML_OPENMP OFF CACHE BOOL "" FORCE)
set(GGML_NATIVE OFF CACHE BOOL "" FORCE)
set(GGML_LLAMAFILE OFF CACHE BOOL "" FORCE)

# v1.6.0 實驗：編入 ggml-vulkan 後端（Whisper Vulkan 引擎選項）。
# 執行期是否真的用 GPU 由 JNI probe 決定（Vulkan instance 與裝置
# 都需 >= 1.2 且支援 16-bit storage），不支援時自動 fallback CPU，
# 預設引擎仍是 Whisper CPU。注意：Mali-G57（紅米 Note 10 5G）原廠
# 驅動僅 Vulkan 1.1，預期 probe 不通過、維持 CPU，這是已知限制。
set(GGML_VULKAN ON CACHE BOOL "" FORCE)

if (ANDROID)
    include(FetchContent)
    # NDK sysroot 只有 Vulkan C headers，ggml-vulkan 需要 C++ 的
    # vulkan.hpp，抓 Khronos 官方 Vulkan-Headers（釘版本）。
    FetchContent_Declare(vulkan_headers
        GIT_REPOSITORY https://github.com/KhronosGroup/Vulkan-Headers.git
        GIT_TAG v1.3.275
        GIT_SHALLOW TRUE)
    FetchContent_MakeAvailable(vulkan_headers)

    # libvulkan 用 NDK sysroot stub（執行期由系統 loader 解析）。
    # ggml-vulkan 用到 Vulkan 1.1 core 符號（vkGetPhysicalDeviceFeatures2
    # 等），api-26/27 stub 未匯出，必須連結 api-28 stub；
    # 代價是 Whisper 引擎需要 Android 9（API 28）以上才能載入原生庫。
    if (CMAKE_HOST_SYSTEM_NAME STREQUAL "Linux")
        set(_ndk_host "linux-x86_64")
    elseif (CMAKE_HOST_SYSTEM_NAME STREQUAL "Darwin")
        set(_ndk_host "darwin-x86_64")
    else()
        set(_ndk_host "windows-x86_64")
    endif()
    set(Vulkan_LIBRARY
        "${CMAKE_ANDROID_NDK}/toolchains/llvm/prebuilt/${_ndk_host}/sysroot/usr/lib/aarch64-linux-android/28/libvulkan.so"
        CACHE FILEPATH "" FORCE)
    set(Vulkan_INCLUDE_DIR "${vulkan_headers_SOURCE_DIR}/include" CACHE PATH "" FORCE)
    # glslc 用 NDK 內含的 host 版（FindVulkan 不會自己去 shader-tools 找）
    set(Vulkan_GLSLC_EXECUTABLE
        "${CMAKE_ANDROID_NDK}/shader-tools/${_ndk_host}/glslc"
        CACHE FILEPATH "" FORCE)

    # 護欄 patch：上游 ggml-vulkan 在 Vulkan instance < 1.2 時直接
    # GGML_ABORT，連 use_gpu=false 的 CPU 路徑都會在列舉裝置時崩潰。
    # 改為標記已初始化、裝置清單為空，讓 whisper 自然 fallback CPU。
    # 釘 v1.7.5 原始碼；pattern 找不到就建置失敗，不靜默產出危險版本。
    set(_ggml_vk_cpp "${CMAKE_CURRENT_SOURCE_DIR}/whisper.cpp/ggml/src/ggml-vulkan/ggml-vulkan.cpp")
    if (EXISTS "${_ggml_vk_cpp}")
        file(READ "${_ggml_vk_cpp}" _ggml_vk_src)
        set(_abort_block "    if (api_version < VK_API_VERSION_1_2) {\n        std::cerr << \"ggml_vulkan: Error: Vulkan 1.2 required.\" << std::endl;\n        GGML_ABORT(\"fatal error\");\n    }")
        set(_graceful_block "    if (api_version < VK_API_VERSION_1_2) {\n        std::cerr << \"ggml_vulkan: Vulkan 1.2 required, no GPU device (CPU fallback).\" << std::endl;\n        vk_instance_initialized = true;\n        return;\n    }")
        if (_ggml_vk_src MATCHES "Vulkan 1.2 required, no GPU device")
            message(STATUS "ggml-vulkan graceful-fallback patch already applied")
        elseif (_ggml_vk_src MATCHES "Vulkan 1.2 required")
            string(REPLACE "${_abort_block}" "${_graceful_block}" _ggml_vk_src "${_ggml_vk_src}")
            file(WRITE "${_ggml_vk_cpp}" "${_ggml_vk_src}")
            message(STATUS "ggml-vulkan graceful-fallback patch applied")
        else()
            message(FATAL_ERROR "ggml-vulkan.cpp pattern not found; expected whisper.cpp v1.7.5. "
                    "Refusing to build an unpatched Vulkan backend that aborts on Vulkan < 1.2 devices.")
        endif()
    endif()
endif()

add_subdirectory(whisper.cpp whisper_build)

add_library(whisper_jni SHARED whisper_jni.cpp)
target_include_directories(whisper_jni PRIVATE whisper.cpp/include whisper.cpp/ggml/include)
if (ANDROID AND DEFINED vulkan_headers_SOURCE_DIR)
    target_include_directories(whisper_jni PRIVATE "${vulkan_headers_SOURCE_DIR}/include")
endif()
target_link_libraries(whisper_jni PRIVATE whisper android log)
