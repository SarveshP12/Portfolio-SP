#pragma once
#include <string>

namespace shapes {

class Shape {
public:
    virtual ~Shape() = default;
    virtual double area() const = 0;
};

class Circle : public Shape {
public:
    explicit Circle(double r) : radius(r) {}
    double area() const override { return 3.14159 * radius * radius; }

private:
    double radius;
};

}  // namespace shapes

inline std::string describe(const shapes::Shape& s) {
    return std::to_string(s.area());
}
