# How we work

This module is made by the engineering and consulting team of [danielwidjojo.dev](https://danielwidjojo.dev).

Every module passes four roles, in this order. Each role hands over a written result.

| Role | Responsible for | Result |
|---|---|---|
| Business analyst | Requirements, gap with standard Odoo, functional tests that show the module does its job | `requirements.md`, `functional-tests.md` |
| Developer | Code, access rights, automatic tests, module README | The module folder |
| Quality assurance | Test plan, positive and negative cases, test report | `functional-tests.md`, `test-report.md` |
| Sales and marketing | Store page, screenshots, user guide | `static/description` in the module, `user-guide.md` |

The documents are in `docs`. A module is released only when no serious problem from quality assurance is open.

**Rules for every module**
- Odoo 19 first, then older versions. Works on Community, and also on Enterprise.
- Depends only on free Odoo apps. Licence LGPL-3.
- Technical names start with `dnw`. Users see plain English.
- We only claim what we have tested. Known limits are written in the README.

Questions: hello@danielwidjojo.dev
