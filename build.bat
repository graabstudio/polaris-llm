@echo off
setlocal
rem Downloads llama.cpp b13638, applies our patch, builds it, and puts the programs in builds\v3.
rem Needs git, CMake, Ninja, Python 3.11+ and the Vulkan SDK in PATH, and:
rem   set LLVM_MINGW=C:\path\to\llvm-mingw     (https://github.com/mstorsjo/llvm-mingw, x86_64 host)
rem Usage: build.bat [folder of the sources, default src\llama.cpp]
rem Use a short path (C:\polaris for example): the build creates long file names.

set ROOT=%~dp0
set SRC=%~f1
if "%~1"=="" set SRC=%ROOT%src\llama.cpp
if not exist "%LLVM_MINGW%\bin\clang++.exe" (echo Set LLVM_MINGW to the folder of llvm-mingw. & exit /b 1)
if "%VULKAN_SDK%"=="" (echo The Vulkan SDK is not installed: VULKAN_SDK is empty. & exit /b 1)
set PATH=%LLVM_MINGW%\bin;%VULKAN_SDK%\Bin;%PATH%

if not exist "%SRC%\CMakeLists.txt" (
  git -c core.autocrlf=false clone --depth 1 --branch b13638 https://github.com/ggml-org/llama.cpp "%SRC%" || exit /b 1
  git -C "%SRC%" -c core.autocrlf=false apply --whitespace=nowarn "%ROOT%patches\polaris-v3-b13638.patch" || exit /b 1
)
if not exist "%SRC%\ggml\src\ggml-vulkan\ggml-vulkan-repack.cpp" (echo The patch is not applied in "%SRC%". & exit /b 1)

cmake -S "%SRC%" -B "%SRC%\build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ ^
  -DGGML_VULKAN=ON -DGGML_WIN_VER=0xA00 "-DCMAKE_C_FLAGS=-D_WIN32_WINNT=0x0A00 -no-canonical-prefixes" "-DCMAKE_CXX_FLAGS=-D_WIN32_WINNT=0x0A00 -no-canonical-prefixes" ^
  -DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON -DGGML_BMI2=ON -DGGML_OPENMP=OFF ^
  -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=ON -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_UI=OFF || exit /b 1
cmake --build "%SRC%\build" -j 8 --target llama-server llama-bench llama-perplexity test-backend-ops || exit /b 1

if not exist "%ROOT%builds\v3" mkdir "%ROOT%builds\v3"
for %%f in (llama-server.exe llama-bench.exe llama-perplexity.exe test-backend-ops.exe) do copy /y "%SRC%\build\bin\%%f" "%ROOT%builds\v3" >nul || exit /b 1
if exist "%SRC%\build\bin\*.dll" copy /y "%SRC%\build\bin\*.dll" "%ROOT%builds\v3" >nul
for %%f in (libc++.dll libunwind.dll libwinpthread-1.dll) do copy /y "%LLVM_MINGW%\x86_64-w64-mingw32\bin\%%f" "%ROOT%builds\v3" >nul || exit /b 1
echo BUILD OK: %ROOT%builds\v3
