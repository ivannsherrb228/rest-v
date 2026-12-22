#pragma once
#include "variant_mine.hpp"
#include <vector>

namespace TaskVariant {
struct TestCase {
    const char* name;
    const char* body;
    std::int64_t expected_sum, expected_kopecks;
    double expected_annual, expected_period;
    bool expected_limit;
    const char* error;
};
struct TestResult {
    std::string name, expected, actual;
    bool passed;
};

inline std::vector<TestResult> runTests() {
    const TestCase cases[] = {
        {"Apartment", R"({"mode":1,"property_type":1,"risk_level":1,"security":0,"months":12,"insured_sum":2000000})",2000000,300000,.15,.15,false,""},
        {"House medium risk secured", R"({"mode":1,"property_type":2,"risk_level":2,"security":1,"months":12,"insured_sum":4000000})",4000000,1125000,.28125,.28125,false,""},
        {"Commercial short term", R"({"mode":1,"property_type":3,"risk_level":3,"security":0,"months":6,"insured_sum":3000000})",3000000,900000,.6,.3,false,""},
        {"Minimum amount term", R"({"mode":1,"property_type":1,"risk_level":1,"security":1,"months":1,"insured_sum":1})",1,0,.135,.01125,false,""},
        {"Maximum amount", R"({"mode":1,"property_type":3,"risk_level":3,"security":0,"months":12,"insured_sum":1000000000})",1000000000,600000000,.6,.6,false,""},
        {"Inverse exact", R"({"mode":2,"property_type":2,"risk_level":2,"security":1,"months":12,"budget":11250})",4000000,1125000,.28125,.28125,false,""},
        {"Inverse floor", R"({"mode":2,"property_type":3,"risk_level":3,"security":0,"months":12,"budget":1})",166,100,.6,.6,false,""},
        {"Inverse capped", R"({"mode":2,"property_type":1,"risk_level":1,"security":1,"months":1,"budget":1000000000})",1000000000,11250000,.135,.01125,true,""},
        {"Invalid mode", R"({"mode":3,"property_type":1,"risk_level":1,"security":0,"months":12,"insured_sum":1})",0,0,0,0,false,"mode must be 1 or 2"},
        {"Bad property", R"({"mode":1,"property_type":4,"risk_level":1,"security":0,"months":12,"insured_sum":1})",0,0,0,0,false,"property_type must be an integer in [1, 3]"},
        {"Fractional risk", R"({"mode":1,"property_type":1,"risk_level":1.5,"security":0,"months":12,"insured_sum":1})",0,0,0,0,false,"risk_level must be an integer in [1, 3]"},
        {"Bad security", R"({"mode":1,"property_type":1,"risk_level":1,"security":2,"months":12,"insured_sum":1})",0,0,0,0,false,"security must be 0 or 1"},
        {"Zero months", R"({"mode":1,"property_type":1,"risk_level":1,"security":0,"months":0,"insured_sum":1})",0,0,0,0,false,"months must be an integer in [1, 12]"},
        {"Excess term", R"({"mode":1,"property_type":1,"risk_level":1,"security":0,"months":13,"insured_sum":1})",0,0,0,0,false,"months must be an integer in [1, 12]"},
        {"Zero sum", R"({"mode":1,"property_type":1,"risk_level":1,"security":0,"months":12,"insured_sum":0})",0,0,0,0,false,"insured_sum must be an integer in [1, 1000000000]"},
        {"Negative budget", R"({"mode":2,"property_type":1,"risk_level":1,"security":0,"months":12,"budget":-1})",0,0,0,0,false,"budget must be an integer in [1, 1000000000]"},
        {"Missing sum", R"({"mode":1,"property_type":1,"risk_level":1,"security":0,"months":12})",0,0,0,0,false,"Missing field: insured_sum"},
        {"Unexpected field", R"({"mode":1,"property_type":1,"risk_level":1,"security":0,"months":12,"insured_sum":1,"budget":1})",0,0,0,0,false,"Unexpected field"},
        {"Invalid numeric type", R"({"mode":"1"})",0,0,0,0,false,"Expected a flat JSON object with numeric fields"},
        {"Duplicate field", R"({"mode":1,"mode":2})",0,0,0,0,false,"Duplicate field: mode"}
    };
    std::vector<TestResult> results;
    for (const auto& tc : cases) {
        const auto in = parse(tc.body);
        const auto error = validate(in);
        TestResult r{tc.name, tc.error, error, false};
        if (std::string(tc.error).empty()) {
            const int expected_mode = std::string(tc.name).rfind("Inverse", 0) == 0 ? 2 : 1;
            Output expected{expected_mode,tc.expected_sum,
                tc.expected_annual,tc.expected_period,tc.expected_kopecks,tc.expected_limit};
            r.expected = to_json(expected);
            if (error.empty()) {
                auto out = calculate(in);
                r.actual = to_json(out);
                r.passed = out.mode == expected_mode && out.insured_sum == tc.expected_sum &&
                  out.premium_kopecks == tc.expected_kopecks &&
                  std::abs(out.annual_tariff_percent-tc.expected_annual)<1e-10 &&
                  std::abs(out.period_tariff_percent-tc.expected_period)<1e-10 &&
                  out.limit_reached == tc.expected_limit;
            }
        } else r.passed = error == tc.error;
        results.push_back(r);
    }
    return results;
}
}
