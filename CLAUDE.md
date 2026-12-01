# Notes for Claude / coding agents

**These rules are only for `michalby/mister-plis-inventory-template` itself.** Before following them, check that
`git remote get-url origin` points there. If this is a lab's own inventory, made from the template, ignore this file; the
lab can delete it or write its own rules.

## Git workflow

For the maintainer's own work. **Everyone else:** work in a fork and open a pull request into `main`.

- **Work goes to `main`.** There are no automated tests here: check the changed files and that the README still matches
  them. Then commit and push to `main` automatically, without being asked, unless the maintainer says otherwise.
- **If a check fails, don't push:** say why.
- **No new branches or pull requests** unless the maintainer asks. If the session has another branch, get the finished
  work into `main`. Never force-push `main`.
- **This is public:** never add a lab's own data.
