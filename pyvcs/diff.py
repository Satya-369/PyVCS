"""Line-based diff using longest common subsequence dynamic programming."""
def lcs_table(a, b):
    rows, cols = len(a), len(b)
    dp = [[0] * (cols + 1) for _ in range(rows + 1)]
    for i in range(rows - 1, -1, -1):
        for j in range(cols - 1, -1, -1):
            dp[i][j] = 1 + dp[i + 1][j + 1] if a[i] == b[j] else max(dp[i + 1][j], dp[i][j + 1])
    return dp

def diff_lines(old_text: str, new_text: str) -> str:
    a, b = old_text.splitlines(), new_text.splitlines()
    dp = lcs_table(a, b)
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            out.append("  " + a[i]); i += 1; j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            out.append("- " + a[i]); i += 1
        else:
            out.append("+ " + b[j]); j += 1
    out.extend("- " + line for line in a[i:])
    out.extend("+ " + line for line in b[j:])
    return "\n".join(out) if out else "(no changes)"
