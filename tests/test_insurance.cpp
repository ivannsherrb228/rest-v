#include "../src/modules/individual/variant_tests.hpp"
#include <iostream>

int main() {
    int passed = 0;
    auto results = TaskVariant::runTests();

    // Дополнительные регрессии для CI. Встроенный набор из 20 тестов
    // сохраняется отдельно для учебного маршрута /admin/run-tests.
    const auto reject = [&](const char* name, const char* json) {
        const auto error = TaskVariant::validate(TaskVariant::parse(json));
        results.push_back({name, "validation error", error.empty() ? "accepted" : error,
                           !error.empty()});
    };
    reject("Rounded fractional risk",
           R"({"mode":1,"property_type":2,"risk_level":2.0000000000000000001,"security":1,"months":12,"insured_sum":4000000})");
    reject("Underflow security",
           R"({"mode":1,"property_type":2,"risk_level":2,"security":1e-9999,"months":12,"insured_sum":4000000})");
    reject("Rounded fractional sum",
           R"({"mode":1,"property_type":2,"risk_level":2,"security":1,"months":12,"insured_sum":1000000000.0000000001})");

    const auto exact = TaskVariant::parse(
        R"({"mode":1.0,"property_type":20e-1,"risk_level":2.00,"security":10e-1,"months":1.2e1,"insured_sum":4e6})");
    const auto error = TaskVariant::validate(exact);
    const bool exact_ok = error.empty() &&
        TaskVariant::calculate(exact).insured_sum == 4000000 &&
        TaskVariant::calculate(exact).premium_kopecks == 1125000;
    results.push_back({"Exact integer notation", "4000000 rubles, premium 11250",
                       exact_ok ? "4000000 rubles, premium 11250" : "incorrect or rejected",
                       exact_ok});
    for (const auto& r : results) {
        if (r.passed) ++passed;
        std::cout << r.name << '\t' << r.expected << '\t' << r.actual
                  << '\t' << (r.passed ? "PASSED" : "FAILED") << '\n';
    }
    std::cout << passed << "/" << results.size() << " passed\n";
    return passed == int(results.size()) ? 0 : 1;
}
