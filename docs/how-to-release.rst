How to Prepare a Release
========================

- export MAINTAINER=meejah@meejah.ca

-  create a branch: git checkout master ; git pull ; git checkout -b
   prepare-release

-  Re-export completions: make completions ; git add
   completions ; git commit -m “completions”
   (this step requires installed bash, zsh, and fish)

-  Update NEWS.md

   - copy-edit
   - add missing credits
   - move this release's entries out of "Upcoming Release" into a new
     "## Release <version> (<date>)" heading below it, like the older
     releases; the date is the day the release is uploaded to PyPI
   - keep "Upcoming Release" at the top of the file with only the
     "(add release-notes here when making PRs)" placeholder line, so the
     next release starts from an empty section

-  make release
   (this step requires having PySequoia installed, and will OpenPGP sign the package )
   then

   - push your branch to the repo!
   - make a pull request to the repo from that branch!
   - wait for CI to finish on your branch!

-  make release-test

   this will

   - verify your GPG signature (debian *cares*, PyPI does not)
   - create a venv and install both packages (source and wheel) in that venv
   - run the tests

-  make release-upload

   this will

   - git add signatures in ./signatures
