# hello_android

There's no `site.py` in here -- like [`hello_desktop`](../hello_desktop),
this example reuses [`examples/hello_site`](../hello_site) and shows it
packaged as a native Android app instead, using `arklight android
scaffold` (Stage 1, see
[`docs/Backends/ANDROID-BACKEND-IMPLEMENTATION.md`](../../docs/Backends/ANDROID-BACKEND-IMPLEMENTATION.md)).

Everything this example produces -- the `arklight build` output and
the scaffolded Gradle/Kotlin project (`app/`, `build.gradle.kts`,
`AndroidManifest.xml`, `.github/workflows/android-build.yml`, ...) --
is generated on demand from these two commands, not committed to the
repository. Regenerate it any time with:

```sh
# From the repository root.
arklight build examples/hello_site/site.py -o examples/hello_android/build
arklight android scaffold examples/hello_android/build -o examples/hello_android/app
```

The first command compiles the example site to static HTML/CSS/JS
(Stage 0, the regular web build -- the same output `hello_desktop`
uses). The second templates an Application-mode Android project
around it (Stage 1 -- no JDK or Android SDK needed for this step,
it's pure file generation).

`arklight android scaffold` reads the app's identity --
`app_name`/`package_id`/`version_name`/`version_code`/`orientation`/
`edge_to_edge` -- from this directory's [`arklight.config.py`](arklight.config.py),
the same way `hello_desktop`'s config supplies its `app_name`/`app_id`.

## Building the APK

Stage 1 only *generates* the project; actually compiling it needs a
JDK and the Android SDK (`arklight android build`, Stage 5, isn't
implemented yet -- see the implementation doc linked above). Until
then, build the scaffolded project directly:

```sh
cd examples/hello_android/app
gradle assembleDebug
```

or open `examples/hello_android/app/` in Android Studio.

You don't need any of that locally, though: the scaffold also writes
`.github/workflows/android-build.yml`, which builds a debug APK,
installs it on a hosted emulator, and checks it actually launches
without crashing -- all on GitHub's own runners. Push this generated
project to a repo (or open a PR against one) and the workflow does
the rest.

**Note:** GitHub only discovers workflows that live at a repo's
*root* `.github/workflows/`. Because this example's `app/` is
scaffolded as a subdirectory of the ARKlight repo itself, that
generated workflow needs to move up before it'll fire:

```sh
mkdir -p .github/workflows
mv examples/hello_android/app/.github/workflows/android-build.yml .github/workflows/
```

`arklight android scaffold` detects this nested-repo layout and
prints the same instruction (it's already generated with the right
working-directory/artifact paths for it -- moving the file is all
that's needed). If you instead copy `app/` out into its own
standalone repo, this isn't necessary -- its `.github/workflows/`
is already at that new repo's root.

A debug build signs with whichever machine's auto-generated
`~/.android/debug.keystore` happens to build it, so a debug APK built
on your own machine won't share a signature with one built by CI --
reinstalling one over the other on the same device fails until you
uninstall first. If you want CI and local builds to interchange
cleanly, generate a shared debug keystore and re-run the scaffold
command above with `--debug-keystore <path>` (see the generated
project's own `README.md`, written by `arklight android scaffold`,
for the exact `keytool` command and where it expects the keystore).

`examples/hello_android/build/` and `app/` are both build-time
generated and gitignored -- see [`.gitignore`](.gitignore) in this
directory.
