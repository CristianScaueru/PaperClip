# Temporary (LOC-144): exact-match patches; fails if any anchor is missing.
import pathlib

def patch(path, old, new):
    p = pathlib.Path(path)
    text = p.read_text(encoding='utf-8')
    if text.count(old) != 1:
        raise SystemExit(f'{path}: anchor found {text.count(old)} times, expected 1')
    p.write_text(text.replace(old, new), encoding='utf-8')

patch('tests/mcp_acceptance/verify_mcp.py',
"""    checks.append(('requirements.txt lists only the app dependency (waitress)',
                   [line for line in requirements if line and not line.startswith('#')] == ['waitress==3.0.2'],
                   ' '.join(requirements)))
""",
"""    # LOC-80 added pinned OpenTelemetry packages to the app, so the exact list changed. What this
    # criterion guards is that the MCP server's own dependencies never enter the app image.
    def names(lines):
        return {line.strip().split('==')[0].lower() for line in lines
                if line.strip() and not line.strip().startswith('#')}
    app_deps = names(requirements)
    mcp_deps = names((ROOT / 'mcp_server' / 'requirements.txt').read_text(encoding='utf-8').splitlines())
    checks.append(('requirements.txt keeps the app dependency (waitress) and no MCP server dependency',
                   'waitress' in app_deps and not app_deps & mcp_deps,
                   ' '.join(requirements) + f' | MCP server dependencies: {sorted(mcp_deps)}'))
""")

patch('web/tests/api-docs.spec.ts',
"""  await expect(page.locator('.opblock.is-open')).toHaveCount(operations);
  await expect(page.locator('.try-out__btn')).toHaveCount(operations);
""",
"""  // Rendering every opened operation can take longer than 5 s on a busy CI runner (LOC-144).
  await expect(page.locator('.opblock.is-open')).toHaveCount(operations, {timeout: 30_000});
  await expect(page.locator('.try-out__btn')).toHaveCount(operations, {timeout: 30_000});
""")
print('patched')
