# Grounded or Not

A small, offline checker for policy-grounded customer support answers.
It splits the answer into claims, compares them against individual policy
passages, and gives a verdict, the closest relevant evidence, and a reason.

## Run

Python 3.10+; no dependencies, model downloads, or API keys.

```bash
python checker.py --demo
python -m unittest -v
```

For your own policy and response, put each in a UTF-8 text file:

```bash
python checker.py --reference policy.txt --answer answer.txt
```

Or import `check(reference, answer)` in Python. Its return value is a
JSON-serializable dictionary with an overall verdict and individual claims.

## Example

Policy: Customers can return unused items within 30 days.
Answer: Customers can return unused items within 30 days, and refunds include
a loyalty bonus.

- **Supported**: Customers can return unused items within 30 days.
- **Unsupported**: refunds include a loyalty bonus.
- Overall: **mixed**.

## Approach

1. Split reference and answer at sentence/list boundaries and some independent
   conjunctions. Preserve decimal amounts.
2. Normalize casing, common inflections, and a handful of transparent aliases.
   Keep token order, numeric values, modal verbs, and qualifiers.
3. Require an ordered normalized match for support. A matched statement with
   explicit opposite negation or a different exact numeric value is flagged
   as contradicted. Related but insufficient evidence is unsupported.
4. If the reference contains conflicting matches, abstain rather than pick one.
   Aggregate per-claim decisions: all supported, mixed, or not supported.

Evidence is copied from policy passages, never generated. Unsupported means
the checker could not establish support, not necessarily that a claim is false.
Contradicted means a rule detected a likely conflict; review is still needed.

## Examples and tests

Six synthetic policies and answers in `examples.json`: supported, unsupported,
mixed, contradiction, off-topic, and dropped condition. The test suite checks
expected labels, overall aggregation, evidence, decimal parsing, empty input,
conflicting references, token order, and modality.

## Limitations / next step

This is a precision-oriented lexical baseline, not a natural-language
entailment engine. It misses valid paraphrases, coreference, and facts supported
across multiple sentences. Splitting can miss compound claims. Negation scope,
conditions, quantifiers, comparative values, and changes in word meaning can
produce wrong labels. It has no omission detection because identifying required
facts needs an explicit user question or rubric.

With more time I would replace the narrow matching rules with a local
natural-language inference model, retaining evidence retrieval and explicit
numeric/condition checks. I'd first build a labeled set of varied support-policy
claims and compare precision and recall against this baseline.

All examples are fictional and there are no secrets or external service calls.
