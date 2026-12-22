#include "../src/modules/individual/variant_tests.hpp"
#include <iostream>

int main() {
    int passed = 0;
    const auto results = TaskVariant::runTests();
    for (const auto& r : results) {
        if (r.passed) ++passed;
        std::cout << r.name << '\t' << r.expected << '\t' << r.actual
                  << '\t' << (r.passed ? "PASSED" : "FAILED") << '\n';
    }
    std::cout << passed << "/" << results.size() << " passed\n";
    return passed == int(results.size()) ? 0 : 1;
}
