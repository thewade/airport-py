# Reverse-engineering notes

Use controlled comparisons and preserve raw values. Never encode a label from a single unexplained sample.

Useful derived values include:

```text
changed_bits = value_a XOR value_b
set_bits     = value & ((1 << width) - 1)
unknown_bits = value & ~known_mask & ((1 << width) - 1)
```

A changed bit is a candidate, not proof. Test it against all existing observations and counterexamples.
