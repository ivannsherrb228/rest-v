cmake_minimum_required(VERSION 3.15)
project(rest_c_server VERSION 1.0)

# ----------------------------------------------------------------------------
# Стандарт C++17 (нужен для inline-переменных и structured bindings)
# ----------------------------------------------------------------------------
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# ----------------------------------------------------------------------------
# Собираем все .cpp и .hpp файлы проекта
# ----------------------------------------------------------------------------
file(GLOB_RECURSE SOURCES "main.cpp" "src/**/*.hpp" "src/**/*.cpp")
add_executable(rest_server ${SOURCES})

# ----------------------------------------------------------------------------
# Многопоточность (используется httplib.h)
# ----------------------------------------------------------------------------
find_package(Threads REQUIRED)
target_link_libraries(rest_server PRIVATE Threads::Threads)

# ----------------------------------------------------------------------------
# Платформенные зависимости
# ----------------------------------------------------------------------------
if(WIN32)
    # Windows: сокеты линкуются отдельно
    target_link_libraries(rest_server PRIVATE ws2_32)
    option(REST_USE_CMAKE_SQLITE "Link SQLite discovered by CMake on Windows" OFF)
    if(REST_USE_CMAKE_SQLITE)
        find_package(SQLite3 REQUIRED)
        target_compile_definitions(rest_server PRIVATE REST_USE_CMAKE_SQLITE=1)
        target_link_libraries(rest_server PRIVATE SQLite::SQLite3)
    endif()
else()
    # Linux / macOS: системная SQLite
    find_package(SQLite3 REQUIRED)
    target_link_libraries(rest_server PRIVATE SQLite::SQLite3)
endif()
enable_testing()
add_executable(test_insurance tests/test_insurance.cpp)
add_test(NAME insurance_module COMMAND test_insurance)
