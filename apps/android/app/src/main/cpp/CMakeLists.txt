cmake_minimum_required(VERSION 3.22)
project(whisper_jni)

# whisper.cpp 原始碼預期位於 app/src/main/cpp/whisper.cpp
# （git submodule add https://github.com/ggml-org/whisper.cpp app/src/main/cpp/whisper.cpp）
set(WHISPER_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(WHISPER_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(WHISPER_BUILD_SERVER OFF CACHE BOOL "" FORCE)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(GGML_OPENMP OFF CACHE BOOL "" FORCE)
set(GGML_NATIVE OFF CACHE BOOL "" FORCE)
set(GGML_LLAMAFILE OFF CACHE BOOL "" FORCE)

add_subdirectory(whisper.cpp whisper_build)

add_library(whisper_jni SHARED whisper_jni.cpp)
target_include_directories(whisper_jni PRIVATE whisper.cpp/include whisper.cpp/ggml/include)
target_link_libraries(whisper_jni PRIVATE whisper android log)
