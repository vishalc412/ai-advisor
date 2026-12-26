set -e
cat > package.json <<'EOF'
{ "name": "tidewater", "version": "1.4.0", "private": true, "packageManager": "pnpm@10.4.0", "scripts": { "test": "vitest run" } }
EOF
printf 'lockfileVersion: "9.0"\n' > pnpm-lock.yaml
printf '# Changelog\n\n## Unreleased\n\n- Berths can be filtered by length\n\n## 1.4.0\n\n- First public version\n' > CHANGELOG.md
printf '# Tidewater\n\nMain branch: `main`. Use pnpm.\n' > AGENTS.md
