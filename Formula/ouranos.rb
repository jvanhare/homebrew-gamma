class Ouranos < Formula
  desc "C++20 library for unstructured meshes in massively parallel environments"
  homepage "https://gitlab.inria.fr/jvanhare/ouranos"
  url "https://gitlab.inria.fr/jvanhare/ouranos/-/archive/v2.0.0/ouranos-v2.0.0.tar.gz"
  sha256 "7eba7f807542aeae384d8e4b6afe0f72f021cfd052cffdd75de493b2f55aacf5"
  license "LGPL-3.0-or-later"

  depends_on "cmake" => :build

  depends_on "cli11"
  depends_on "fmt"
  depends_on "inja"
  depends_on "libmeshb"
  depends_on "metis-i64-r64"
  depends_on "nanobench"
  depends_on "nlohmann-json"
  depends_on "nlopt"
  depends_on "open-mpi"
  depends_on "parmetis-i64-r64"
  depends_on "pugixml"
  depends_on "reproc"
  depends_on "scotch-i64"
  depends_on "tetgen"
  depends_on "tomlplusplus"

  def install
    args = %W[
      -DBUILD_SHARED_LIBS=ON
      -DCMAKE_INSTALL_RPATH=#{rpath}
      -DRNS_I64=ON
      -DRNS_R64=ON
      -DRNS_ENABLE_PARMETIS=ON
      -DRNS_ENABLE_TETGEN=ON
    ]
    system "cmake", "-S", ".", "-B", "build", *args, *std_cmake_args
    system "cmake", "--build", "build"
    system "cmake", "--install", "build"
  end

  test do
    assert_match "Compiled with 64-bit integer", shell_output("#{bin}/rns version")

    (testpath/"CMakeLists.txt").write <<~CMAKE
      cmake_minimum_required(VERSION 3.24)
      project(main LANGUAGES C CXX)
      set(CMAKE_CXX_STANDARD 20)
      set(CMAKE_CXX_STANDARD_REQUIRED ON)
      find_package(ouranos REQUIRED)
      add_executable(main main.cpp)
      target_link_libraries(main PRIVATE ouranos::ouranos)
    CMAKE

    (testpath/"main.cpp").write <<~CPP
      #include <cstdlib>
      #include <memory>

      #include "ouranos/config.h"
      #include "ouranos/kernel/context.hpp"
      #include "ouranos/kernel/mpi_wrapper.hpp"
      #include "ouranos/mesh/mesh.hpp"

      auto main(int argc, char *argv[]) -> int {
        Ouranos::Kernel::MPI::init(&argc, &argv);
        auto rns = std::make_shared<Ouranos::Kernel::Context>();
        auto msh = Ouranos::Mesh::read_unit_square_132(rns);
        msh.print_statistics();
        Ouranos::Kernel::MPI::finalize();
        return EXIT_SUCCESS;
      }
    CPP

    system "cmake", "-S", ".", "-B", "build",
           "-DCMAKE_PREFIX_PATH=#{opt_prefix};#{HOMEBREW_PREFIX}"
    system "cmake", "--build", "build"
    system "./build/main"
  end
end
