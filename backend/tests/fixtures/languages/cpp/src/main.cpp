#include <iostream>
#include <cstdlib>
#include "shapes.hpp"

namespace app {

// Prints the area of a few shapes.
int run() {
    shapes::Circle c(2.0);
    const char* unit = std::getenv("UNIT");
    std::cout << describe(c) << (unit ? unit : "") << std::endl;
    return 0;
}

}  // namespace app

int main() {
    return app::run();
}
