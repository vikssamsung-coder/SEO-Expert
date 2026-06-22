#!/bin/bash
# ============================================================
#  Bigul SEO Evaluator - macOS launcher (double-click me)
#  Reads ANTHROPIC_API_KEY from your environment.
#  First time only, make it executable:  chmod +x run.command
# ============================================================

cd "$(dirname "$0")"

# Finder-launched .command files do NOT inherit your shell env,
# so source your profile to expose ANTHROPIC_API_KEY exported there.
[ -f "$HOME/.zprofile" ]     && source "$HOME/.zprofile"     2>/dev/null
[ -f "$HOME/.zshrc" ]        && source "$HOME/.zshrc"        2>/dev/null
[ -f "$HOME/.bash_profile" ] && source "$HOME/.bash_profile" 2>/dev/null

if [ -z "$ANTHROPIC_API_KEY" ] && [ ! -f ".streamlit/secrets.toml" ]; then
  echo ""
  echo "  [ERROR] No API key found."
  echo "  Either export ANTHROPIC_API_KEY in ~/.zshrc, OR create the file"
  echo "  .streamlit/secrets.toml in this folder (recommended — see DEPLOY.md)."
  echo ""
  read -n 1 -s -r -p "Press any key to close."
  exit 1
fi

# --- create / reuse a local virtual environment ---
if [ ! -x ".venv/bin/python" ]; then
  echo "Creating virtual environment (first run only)..."
  python3 -m venv .venv
fi
source .venv/bin/activate

# --- install dependencies (no-op once satisfied) ---
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
python -m playwright install chromium

echo ""
echo "Starting Bigul SEO Evaluator... (a browser tab will open)"
echo "Press Ctrl+C in this window to stop."
echo ""
python -m streamlit run app.py
