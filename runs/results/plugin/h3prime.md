# H3': LLM consensus on top of the plug-in (pre-registered, run once)

Pre-registration: `research/prereg/plugin_h3prime_prereg.md`. Points [95% paper-clustered bootstrap CI].

**Primary (817 test-split questions): U5 - P = -1.4 [-3.4, +0.6] (p 0.173, n 817) -> not established.**
Accuracy: P 54.9%, U5 53.5%.

Secondary:
- U5 - P (all 1,160): -0.4 [-2.0, +1.3] (p 0.681, n 1160)
- U5 - P (test, familiar): +9.7 [+6.0, +13.7] (p 0.000, n 231)
- U5 - P (test, unfamiliar): -16.7 [-22.2, -11.4] (p 0.000, n 203)
- switch share (test): 19.3%
- accuracy on switched questions (test): U5 / P: 62.0% / 69.3%
- U6|qwen3-8b - P (test): -0.3 [-1.7, +1.3] (p 0.740, n 817)
- U5 - A1|qwen3-8b (test): +2.9 [-1.8, +7.3] (p 0.210, n 817)
- U6|llama-3.1-8b - P (test): -0.7 [-2.4, +1.0] (p 0.374, n 817)
- U5 - A1|llama-3.1-8b (test): +6.7 [+1.2, +12.1] (p 0.019, n 817)
