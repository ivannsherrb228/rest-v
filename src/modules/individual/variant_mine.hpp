#pragma once
#include <string>
#include <map>
#include <set>
#include <regex>
#include <sstream>
#include <locale>
#include <iomanip>
#include <cmath>
#include <algorithm>
#include <cstdint>

namespace TaskVariant {

inline constexpr std::int64_t MAX_SUM = 1000000000;
inline constexpr std::int64_t ANNUAL_DEN = 100000000;
inline constexpr std::int64_t PERIOD_DEN = ANNUAL_DEN * 12;
inline constexpr std::int64_t BASE_BP[] = {15, 25, 40};
inline constexpr std::int64_t RISK_PCT[] = {100, 125, 150};
inline constexpr std::int64_t SECURITY_PCT[] = {100, 90};

struct Input {
    std::map<std::string, double> values;
    std::set<std::string> fractional_fields;
    std::string error;
};

struct Output {
    int mode;
    std::int64_t insured_sum;
    double annual_tariff_percent, period_tariff_percent;
    std::int64_t premium_kopecks;
    bool limit_reached;
};

// Проверяем целочисленность исходной записи JSON, до округления в double.
// Например, 2.0000000000000000001 и 1e-9999 не являются целыми числами.
inline bool isExactInteger(const std::string& number) {
    const auto exponent_pos = number.find_first_of("eE");
    const auto mantissa_end = exponent_pos == std::string::npos
        ? number.size() : exponent_pos;
    const auto dot = number.find('.');
    const int decimals = dot < mantissa_end
        ? static_cast<int>(mantissa_end - dot - 1) : 0;
    int trailing_zeros = 0;
    bool nonzero = false;
    for (std::size_t i = 0; i < mantissa_end; ++i) {
        const char ch = number[i];
        if (ch == '-' || ch == '.') continue;
        if (ch == '0') ++trailing_zeros;
        else { nonzero = true; trailing_zeros = 0; }
    }
    if (!nonzero) return true;

    int exponent = 0;
    if (exponent_pos != std::string::npos) {
        std::size_t i = exponent_pos + 1;
        const bool negative = number[i] == '-';
        if (number[i] == '+' || number[i] == '-') ++i;
        // Тело запроса ограничено 4096 байтами; насыщение предотвращает
        // переполнение при очень длинном показателе степени.
        for (; i < number.size(); ++i)
            exponent = std::min(8192, exponent * 10 + number[i] - '0');
        if (negative) exponent = -exponent;
    }
    return exponent >= decimals - trailing_zeros;
}

// Разбор плоского объекта: фиксированные имена, только числа JSON.
inline Input parse(const std::string& body) {
    Input in{};
    in.error = "Expected a flat JSON object with numeric fields";
    if (body.size() > 4096) return in;
    static const std::regex start(R"rx([ \t\r\n]*\{[ \t\r\n]*)rx");
    static const std::regex field(
        R"rx([ \t\r\n]*"([a-z_]+)"[ \t\r\n]*:[ \t\r\n]*(-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)[ \t\r\n]*([,}]))rx");
    static const std::regex end(R"rx([ \t\r\n]*)rx");
    auto pos = body.cbegin();
    std::smatch match;
    if (!std::regex_search(pos, body.cend(), match, start,
                           std::regex_constants::match_continuous)) return in;
    pos = match[0].second;
    if (pos != body.cend() && *pos == '}') {
        ++pos;
    } else {
        for (;;) {
            if (!std::regex_search(pos, body.cend(), match, field,
                                   std::regex_constants::match_continuous)) return in;
            const std::string key = match[1].str();
            if (in.values.count(key)) {
                in.error = "Duplicate field: " + key;
                return in;
            }
            // Классическая локаль: десятичный разделитель — точка.
            std::istringstream number(match[2].str());
            number.imbue(std::locale::classic());
            double value = 0;
            number >> value;
            if (!number || !number.eof() || !std::isfinite(value)) {
                in.error = "Number out of range: " + key;
                return in;
            }
            if (!isExactInteger(match[2].str())) in.fractional_fields.insert(key);
            in.values[key] = value;
            pos = match[0].second;
            if (match[3].str() == "}") break;
        }
    }
    if (std::regex_match(pos, body.cend(), end)) in.error.clear();
    return in;
}

// Проверка целочисленного значения и диапазона.
inline bool inRange(double x, double lo, double hi) {
    return std::isfinite(x) && x >= lo && x <= hi && std::floor(x) == x;
}

inline std::string validate(const Input& in) {
    if (!in.error.empty()) return in.error;
    const auto& v = in.values;
    for (const char* key : {"mode", "property_type", "risk_level",
                            "security", "months"}) {
        if (!v.count(key)) return std::string("Missing field: ") + key;
    }
    const double mode = v.at("mode");
    if (in.fractional_fields.count("mode") || (mode != 1 && mode != 2)) return "mode must be 1 or 2";
    const std::string required = mode == 1 ? "insured_sum" : "budget";
    if (!v.count(required)) return "Missing field: " + required;
    if (v.size() != 6) return "Unexpected field";
    if (in.fractional_fields.count("property_type") || !inRange(v.at("property_type"), 1, 3))
        return "property_type must be an integer in [1, 3]";
    if (in.fractional_fields.count("risk_level") || !inRange(v.at("risk_level"), 1, 3))
        return "risk_level must be an integer in [1, 3]";
    if (in.fractional_fields.count("security") || !inRange(v.at("security"), 0, 1))
        return "security must be 0 or 1";
    if (in.fractional_fields.count("months") || !inRange(v.at("months"), 1, 12))
        return "months must be an integer in [1, 12]";
    if (in.fractional_fields.count(required) || !inRange(v.at(required), 1, MAX_SUM))
        return required + " must be an integer in [1, 1000000000]";
    return "";
}

// Числитель годового тарифа в точном целочисленном представлении.
inline std::int64_t annualNumerator(int type, int risk, int security) {
    return BASE_BP[type - 1] * RISK_PCT[risk - 1] * SECURITY_PCT[security];
}

// Прямая задача: премия в копейках, округление до ближайшей копейки.
inline std::int64_t calculatePremium(std::int64_t sum, std::int64_t num) {
    return (sum * num * 100 + PERIOD_DEN / 2) / PERIOD_DEN;
}

// Обратная задача: максимальная целая сумма в рублях без превышения бюджета
// по неокруглённой премии; результат ограничен диапазоном модели.
inline std::int64_t calculateInsuredSum(std::int64_t budget, std::int64_t num) {
    return std::min(MAX_SUM, budget * PERIOD_DEN / num);
}

// Вызывается после успешной validate().
inline Output calculate(const Input& in) {
    const auto& v = in.values;
    const int mode = int(v.at("mode"));
    const auto annual = annualNumerator(int(v.at("property_type")),
        int(v.at("risk_level")), int(v.at("security")));
    const auto num = annual * std::int64_t(v.at("months"));
    const auto sum = mode == 1 ? std::int64_t(v.at("insured_sum"))
        : calculateInsuredSum(std::int64_t(v.at("budget")), num);
    return {mode, sum, 100.0 * annual / ANNUAL_DEN,
        100.0 * num / PERIOD_DEN, calculatePremium(sum, num),
        mode == 2 && sum == MAX_SUM};
}

inline std::string to_json(const Output& out) {
    std::ostringstream s;
    s.imbue(std::locale::classic());
    s << std::setprecision(12)
      << "{\"mode\":" << out.mode
      << ",\"insured_sum\":" << out.insured_sum
      << ",\"annual_tariff_percent\":" << out.annual_tariff_percent
      << ",\"period_tariff_percent\":" << out.period_tariff_percent
      << ",\"premium\":" << std::fixed << std::setprecision(2)
      << out.premium_kopecks / 100.0
      << ",\"limit_reached\":" << (out.limit_reached ? "true" : "false") << "}";
    return s.str();
}

} // namespace TaskVariant
