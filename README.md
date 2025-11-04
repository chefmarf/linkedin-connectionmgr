# LinkedIn Connection Manager Agent

> ⚠️ **Disclaimer:** Automating actions on LinkedIn may violate LinkedIn's Terms of
> Service. Proceed only if you have verified that your usage complies with all
> applicable agreements and legal requirements. This project is provided for
> educational purposes without any warranty.

This project provides a configurable agent that reviews your pending LinkedIn
connection requests and automatically accepts, ignores, or flags them for manual
review based on rules that you define.

## Features
- Playwright-driven browser automation (Chromium) with session cookie authentication
- YAML-based rule engine using expressive boolean expressions
- Dry-run mode with rich console output for safe testing
- Extensible Python package structure ready for custom logic

## Getting Started

1. **Install dependencies**

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   playwright install chromium
   ```

2. **Capture your LinkedIn `li_at` session cookie**

   - Log in to LinkedIn in your browser.
   - Use the browser developer tools to copy the `li_at` cookie value for
     `.linkedin.com`.
   - Export it as an environment variable before running the agent:

     ```bash
     export LINKEDIN_LI_AT="<your_li_at_cookie_here>"
     ```

3. **Review and customise the rule configuration**

   - Copy `config/criteria.example.yaml` to `config/criteria.yaml`.
   - Adjust the `parameters` and `rules` section to reflect your acceptance criteria.
   - Each rule uses a Python-like expression evaluated with access to:
     - `profile`: dictionary of the connection request data (name, headline, note,
       mutual connections, etc.)
     - `parameters`: your custom values defined in the YAML file
     - helper functions `contains_any(text, [terms])` and `contains_all(text, [terms])`

4. **Run the agent in dry-run mode (default)**

   ```bash
   python -m src.main --config config/criteria.yaml --headless
   ```

   The agent will print a summary table of pending invitations and show what action
   it _would_ take without interacting with LinkedIn.

5. **Apply decisions**

   Once satisfied with the simulation, disable dry-run either in the YAML file or
   via the CLI:

   ```bash
   python -m src.main --config config/criteria.yaml --apply
   ```

   The agent will accept or ignore invitations according to your rules.

## Rule Writing Tips
- Rules are evaluated in ascending `priority` order (lower numbers first).
- The first rule whose `when` expression returns `True` determines the action.
- The agent currently supports actions: `accept`, `reject`, `ignore`, `review`,
  `message` (`message` is logged but not automated in this scaffold).
- Set `default_action` to `review` to require manual inspection for invitations
  that match no rule.

## Development
- `src/` contains the Python package:
  - `config.py`: configuration models and loader
  - `criteria_engine.py`: rule evaluation logic
  - `linkedin_client.py`: Playwright wrapper for invitation scraping & actions
  - `agent.py`: orchestrates rule evaluation and actions
  - `main.py`: CLI entrypoint using `click`

Feel free to extend the client with additional LinkedIn interactions (e.g. sending
messages after acceptance). Always test new selectors against LinkedIn's current
DOM, as it changes frequently.