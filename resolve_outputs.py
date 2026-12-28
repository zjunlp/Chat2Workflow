"""Validate Dify outputs before sending non-file fields to the text judge."""


def validate_outputs(outputs, task, file_rules, test_key):
    """Return non-file fields, {} for file-only success, or None for invalid outputs."""
    if not isinstance(outputs, dict) or not outputs:
        return None
    if not file_rules:
        return outputs

    # Select the end node from the test case, never from the returned keys.
    expected = task["output_var"]
    if isinstance(expected[0], list):
        expected = expected[task["output_var_index"][test_key]]
    if outputs.keys() != set(expected):
        return None

    for name in file_rules.keys() & outputs.keys():
        rule = file_rules[name]
        extension = rule[test_key] if isinstance(rule, dict) else rule
        files = outputs[name]
        if isinstance(files, dict):
            files = [files]
        if not isinstance(files, list) or not files:
            return None
        for file in files:
            if not isinstance(file, dict) or file.get("extension") != extension:
                return None

    return {name: value for name, value in outputs.items() if name not in file_rules}
