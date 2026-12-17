# act-lite

act-lite is an open-source code engine for AI agents from act101. It parses
source files with tree-sitter and answers structural questions without reading
whole files: a file's skeleton, its symbols, a repository outline, where a
symbol is defined, and where it is used. It also measures code health:
functions over size, nesting, branching or parameter thresholds, the files
where complexity concentrates, and duplicated code. It maps file
dependencies: the import edges of a scope, file-level cycles, coupling counts
per file, and the files that depend on a given file. It does not edit code. It also sequesters a project's secrets out of the working
tree and runs commands with them injected and redacted (`act-lite env`); the
only file it writes is the project's `.env`, and only the value tokens of the
lines it sequesters.

act-lite ships one binary, `act-lite`, with four commands:

- `act-lite query` runs one query and prints JSON.
- `act-lite analyze` runs one code-health or dependency analysis and prints
  JSON.
- `act-lite mcp serve` serves the same queries and analyses as MCP tools over
  stdio.
- `act-lite env` sequesters secrets, lists them by name, and runs commands
  with them injected and their output redacted.

## Languages

act-lite supports 43 languages:

Astro, Bash, C, C#, C++, CMake, CSS, Dart, Dockerfile, Elixir, Go, GraphQL,
HCL/Terraform, HTML, Java, JavaScript, JSX, JSON, JSONC, Julia, Kotlin, Lua,
Make, Markdown, Nix, PHP, Protocol Buffers, Python, R, Ruby, Rust, Scala, SCSS,
SQL, Svelte, Swift, TOML, TSX, TypeScript, Vue, XML, YAML, Zig.

A file in any other language is refused with an error that names its
extension and lists these languages.

A file is recognized by its name first, then by its extension. The names are
exact and case-sensitive. The ten languages added after the first thirty are
recognized as follows; a file with any other name or extension stays in the
language it had, or stays unrecognized (`mytsconfig.json` is JSON,
`Makefile.bak` and `cmakelists.txt` are unrecognized):

| Language | File names | Extensions |
|---|---|---|
| JSONC | `tsconfig.json`, `jsconfig.json`, `tsconfig.*.json`, `jsconfig.*.json`, `devcontainer.json`, `.devcontainer.json`, `.eslintrc.json` | `.jsonc`, `.code-workspace` |
| XML | none | `.xml`, `.xsd`, `.xsl`, `.xslt`, `.svg`, `.plist`, `.csproj`, `.fsproj`, `.vbproj`, `.props`, `.targets`, `.resx`, `.xaml` |
| GraphQL | none | `.graphql`, `.graphqls`, `.gql` |
| Protocol Buffers | none | `.proto` |
| Make | `Makefile`, `makefile`, `GNUmakefile` | `.mk`, `.mak` |
| CMake | `CMakeLists.txt` | `.cmake` |
| Zig | none | `.zig` |
| R | `.Rprofile` | `.R`, `.r` |
| Julia | none | `.jl` |
| Nix | none | `.nix` |

In `tsconfig.*.json` and `jsconfig.*.json`, `*` is one or more characters. Any
other `.json` file, such as `.vscode/settings.json`, stays JSON.

Vue, Svelte and Astro component files are recognized by their extension only:
`.vue`, `.svelte` and `.astro`. SvelteKit route files (`+page.svelte`,
`+layout.svelte`) and Astro pages (`src/pages/index.astro`) are found by that
extension. Svelte modules (`x.svelte.ts`, `x.svelte.js`) stay TypeScript and
JavaScript. `Counter.vue.bak`, `x.vuex` and `.mdx` files are unrecognized.

### Capabilities by language

| Language | `skeleton`, `symbols` | `definition` | `references` | `callers`, `callees`, `implementations` | `patterns` | `hotspots` | `clones` |
|---|---|---|---|---|---|---|---|
| Astro | yes (structure and regions) | name-level (regions; HTML rules in templates) | name-level | needs a language server | yes (script regions) | yes (script regions) | yes (script regions) |
| Bash | yes | tree-sitter | name-level | not available | yes | yes | yes |
| C | yes | tree-sitter | language server | language server | yes | yes | yes |
| C# | yes | tree-sitter | language server | language server | yes | yes | yes |
| C++ | yes | tree-sitter | language server | language server | yes | yes | yes |
| CMake | yes | tree-sitter; case-sensitive names | name-level | not available | not applicable | not applicable | not applicable |
| CSS | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| Dart | yes | tree-sitter | language server | language server | yes | yes | yes |
| Dockerfile | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| Elixir | yes | tree-sitter | language server | language server | yes | yes | yes |
| Go | yes | tree-sitter | language server | language server | yes | yes | yes |
| GraphQL | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| HCL/Terraform | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| HTML | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| Java | yes | tree-sitter | language server | language server | yes | yes | yes |
| JavaScript | yes | tree-sitter | language server | language server | yes | yes | yes |
| JSX | yes | tree-sitter | language server | language server | yes | yes | yes |
| JSON | yes | tree-sitter; keys without quotes | name-level | not available | not applicable | not applicable | not applicable |
| JSONC | yes | tree-sitter; keys without quotes | name-level | not available | not applicable | not applicable | not applicable |
| Julia | yes | tree-sitter; dotted names | name-level | not available | yes | yes | yes |
| Kotlin | yes | tree-sitter | language server | language server | yes | yes | yes |
| Lua | yes | tree-sitter | name-level | not available | yes | yes | yes |
| Make | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| Markdown | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| Nix | yes | tree-sitter; parameters, dotted attribute paths | name-level | not available | not applicable | not applicable | not applicable |
| PHP | yes | tree-sitter | language server | language server | yes | yes | yes |
| Protocol Buffers | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| Python | yes | tree-sitter | language server | language server | yes | yes | yes |
| R | yes | tree-sitter; parameters | name-level | not available | yes | yes | yes |
| Ruby | yes | tree-sitter | language server | language server | yes | yes | yes |
| Rust | yes | tree-sitter | language server | language server | yes | yes | yes |
| Scala | yes | tree-sitter | language server | language server | yes | yes | yes |
| SCSS | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| SQL | yes | tree-sitter | language server | language server | not applicable | not applicable | not applicable |
| Svelte | yes (structure and regions) | name-level (regions; HTML rules in templates) | name-level | needs a language server | yes (script regions) | yes (script regions) | yes (script regions) |
| Swift | yes | tree-sitter | language server | language server | yes | yes | yes |
| TOML | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| TSX | yes | tree-sitter | language server | language server | yes | yes | yes |
| TypeScript | yes | tree-sitter | language server | language server | yes | yes | yes |
| Vue | yes (structure and regions) | name-level (regions; HTML rules in templates) | name-level | needs a language server | yes (script regions) | yes (script regions) | yes (script regions) |
| XML | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| YAML | yes | tree-sitter | name-level | not available | not applicable | not applicable | not applicable |
| Zig | yes | tree-sitter; parameters are not declarations | name-level | not available | yes | yes | yes |

`skeleton`, `symbols`, `symbols-batch` and `repo-outline` work for every
language, and `definition` uses tree-sitter for every language. `references`
and the three call queries use a language server where the table says
`language server`; the table's `references` cell is `name-level` for a
language with no server. A language with a server falls back to a name-level
search when its server is not installed (see [`act-lite query`](#act-lite-query)).
`not available` means that the query fails with an error that names the
language and says that act-lite has no language server for it. The analyzer
columns say `yes` for the 23 languages the analyzers support,
`yes (script regions)` for Vue, Svelte and Astro, and `not applicable` for the
17 data, schema and markup formats (see
[Code-health analyzers](#code-health-analyzers)).

`definition` notes. JSON and JSONC keys are returned without their quotes. A
CMake name matches by exact text, so `ADD_TOOL(cli)` does not find
`function(add_tool …)`. Nix and Julia match a dotted name (`packages.default`,
`Base.show`) as a whole. A function parameter is a declaration in R and Nix; a
Zig parameter is not.

Examples for the added languages:

```bash
act-lite query skeleton Makefile                  # targets, variables, includes
act-lite query symbols schema.graphql             # types, fields, enum values
act-lite query references Order --file shop.proto --line 5 --column 9   # name matches
```

### Limits of the added languages

**JSONC.** `//` and `/* */` comments are comments: a key-like text inside one
is not reported. A trailing comma before `}` or `]` is not valid in the
grammar: the file parses with error recovery, `symbols` carries
`"parse_error": true`, and every key is still reported at its location. JSONC
answers like JSON for the same content: skeleton and symbols give the same
names, and the symbols names keep their quotes.

**XML.** An `element` in the skeleton is an element, and in the symbols an
element name is a `class` and an attribute name a `field`. There are no
build-system semantics: a Maven `<dependency>` or an MSBuild
`<PackageReference>` is an element like any other, no dependency is reported,
`${…}` properties are not expanded, parent POMs, imports and includes are not
followed, and namespace prefixes are not resolved. Text content, comments,
processing instructions, the XML declaration, `DOCTYPE` and internal DTD
declarations are not reported. act-lite reads UTF-8 only:
a binary property list (`bplist00`) or a UTF-16 file named `.plist` or `.xml`
is refused by `query` with the not-UTF-8 error, and `repo-outline --symbols`
lists it without symbols.

**GraphQL.** Types, interfaces, inputs, enums, unions, scalars, directives,
named operations and fragments are declarations; fields and enum values are
symbols. A schema extension without a body, such as
`extend schema @link(url: "x")` (the Apollo Federation header), is not
accepted by the grammar: its error recovery swallows the first definition
after it, and the result carries `parse_error: true`. With a body
(`extend schema @link(url: "x") { query: Q }`) the file parses cleanly. Not
reported: `schema { … }`, anonymous operations, field arguments, operation
variables and selections.

**Protocol Buffers.** Messages, enums, services and `rpc` methods are
declarations; fields and enum values are symbols; `import` and `package` are
skeleton entries. Not reported: `syntax`, `option`, `reserved`, and `extend`
blocks with the fields in them. A proto2 `group` is reported as a `struct`
(its message) and a `field` (the group name as written). A qualified type such
as `shop.v1.Order` is matched one identifier at a time, so `Order` there is a
reference to `Order`, and a `package` name has no references.

**Make.** Targets are functions and variable assignments are variables;
GNU special targets (`.PHONY`) and target-specific assignments are not
reported. Recipes are not run and not parsed as shell, variables are not
expanded, conditionals are not evaluated (an assignment in each branch of an
`ifeq` is reported once per branch), included files are not read, and targets
created by `$(eval …)` or by expanded variables are not reported.

**CMake.** Configuration is not run. Variables, generator expressions and
`if()` conditions are not evaluated: a command inside `if(WITH_TESTS)` is
reported whatever the option's value. `include()`d files and subdirectories
are not read, and a call such as `add_tool(cli)` is a use, not a target. The
built-in commands are recognized in any letter case, but name matches are
case-sensitive: `ADD_TOOL(cli)` is not a reference to `function(add_tool …)`.

**Zig.** tree-sitter-zig requires at least one member, so an empty
`struct {}`, `enum {}`, `union {}` or `opaque {}` parses with an error node:
navigation results carry `parse_error: true`, and an analyzer lists the file
in `parse_failures` and says `complete: false`. `comptime` is not evaluated:
a type built by a call (`const T = List(u8)`) is a `constant`, not a `struct`.
`usingnamespace` is not modeled. Parameters are not declarations.
`test "name" { … }` is a `function` in `skeleton` and `symbols`, named by the
string content (`test "point len"` is named `point len`); `test name { … }` (a
doctest) is a use of `name`, not a declaration.

**R.** A function is an assignment whose value is a `function` or `\(…)`
definition. Not modeled: `function(…) -> name`, assignments inside function
bodies other than functions, `assign()`, and classes made by calls
(`setClass`, `setRefClass` and `R6Class`).

**Julia.** Each method of a function is a separate entry, and multiple
dispatch is not resolved. `export` statements are not reported. Not modeled:
functions defined by macros or `@eval`, anonymous functions and `do` blocks
(the analyzers do measure them).

**Nix.** Results are structural, not evaluated: `//`, `rec`, `with`,
overlays, `lib.mkIf`, `lib.mkMerge` and the module system are not applied. A
binding under `mkIf false { … }` is reported, `a // b` reports the bindings
of both sides as written, an interpolated attribute name is reported as
written, and `imports = [ ./a.nix ]` is a binding whose list is not followed.
The kind comes from the syntax of the bound expression.

Every `references` answer for the ten added languages is a name match, as the
next section says; none of them has a language server.

### Vue, Svelte and Astro components

A component file holds code in regions: script, frontmatter and style
elements inside a template. act-lite parses the file with the framework's
grammar, finds the regions in that tree, and parses each region with the
grammar of its language. Every location in a result (a range, a byte offset,
a reference position, an analyzer range, a parse failure) is a position in
the component file, so it points at the code as written there.

| | Vue | Svelte | Astro |
|---|---|---|---|
| Files | `.vue` | `.svelte` | `.astro` |
| Framework grammar | `tree-sitter-vue-next` 0.1.0 | `tree-sitter-svelte-ng` 1.0.2 | `tree-sitter-astro-next` 0.1.1 |
| Structure | top-level blocks; `<template>` elements, `id` and `class` values | top-level script and style blocks; markup elements, `id` and `class` values; `{#snippet}` | frontmatter block; script and style blocks; template elements, `id` and `class` values |
| Script regions | each top-level `<script>` and `<script setup>`: JavaScript, JSX, TypeScript or TSX by `lang` | each top-level `<script>` (the instance script and the module script): JavaScript or TypeScript by `lang` | the frontmatter (TypeScript); each `<script>` at any depth: TypeScript when Astro processes it, JavaScript when inline; data blocks are not regions |
| Style regions | each top-level `<style>`: CSS or SCSS | each top-level `<style>`: CSS or SCSS | each `<style>` at any depth: CSS or SCSS |
| Declarations | the JavaScript, TypeScript, CSS and SCSS rules, in each region | the same | the same |
| `references`, `definition` | name-level | name-level | name-level |
| Code-health analyzers | yes (script regions) | yes (script regions) | yes (frontmatter and script regions) |
| Not read as code | template expressions; `<template lang="pug">` and other template languages; custom blocks; an unsupported `lang`; `<script>` below the top level | template expressions and block tags; an unsupported `lang`; `<script>` inside markup | template expressions and attribute expressions; an unsupported `lang` |
| Dependency analyzers | not supported (`supported: false`) | not supported (`supported: false`) | not supported (`supported: false`) |
| Level | `script analysis` | `script analysis` | `script analysis` |

The level `script analysis` means: the structure, the declarations of the
script and style regions, name-level `references` and `definition`, and the
three code-health analyzers on the script regions. A framework at
`structural only` would give the structure without region declarations or
analyzer support; none of the three is at that level.

**Regions.** A Vue `<script>` or `<style>` below the top level is not a
region (Vue does not process it), and neither is a custom block (`<i18n>`,
`<docs>`, or any other top-level element that is not `<template>`, `<script>`
or `<style>`). A Svelte `<script>` or `<style>` inside markup, for example in
`<svelte:head>`, is not a region: Svelte passes it to the page. An Astro
frontmatter runs from the opening `---` to the next `---` line. Each region
is a separate unit, with its own parse and its own scope: two script regions
of one file are never parsed together. act-lite does not check the
frameworks' block rules (at most one `<script setup>`, one instance script):
a file that breaks them is analyzed region by region, without an error.

**Language selection.**

| Region | Attribute | Language |
|---|---|---|
| Vue `<script>` | no `lang`, or `lang="js"` / `"jsx"` / `"ts"` / `"tsx"` | JavaScript / JSX / TypeScript / TSX |
| Svelte `<script>` | no `lang`, or `lang="js"` / `"ts"` | JavaScript / TypeScript |
| Astro frontmatter | none | TypeScript |
| Astro `<script>` | no attribute, or only `src` (Astro processes the script) | TypeScript |
| Astro `<script>` | any other attribute, such as `is:inline`, `type="module"` or `define:vars` (Astro sends the script unchanged) | JavaScript |
| Astro `<script>` | a `type` that is not empty, not `module` and not a JavaScript MIME type, such as `application/ld+json` | a data block: reported as a block, not code |
| Astro `<script>` | a `type` written as an expression, such as `type={kind}` or a backtick string (its value is known only when the page runs) | an unsupported language: not read, listed in `regions_not_analyzed` |
| `<style>` | no `lang`, or `lang="css"` / `"scss"` | CSS / SCSS |
| Vue `<template>` | no `lang`, or `lang="html"` | its elements are structure |

Any other `lang` value (`coffee`, `less`, `sass`, `stylus`, `pug`, …) is a
language act-lite does not read: the element is reported as a block and its
content is not parsed. Attribute values are compared byte for byte and
case-sensitively, except Astro's `type`, which follows HTML: surrounding
whitespace is removed and the comparison ignores ASCII case. When an element
has the attribute twice, the first one counts.

**Empty and malformed regions.** An element with no content
(`<style></style>`, `<script src="x.js"></script>`, Astro's
`<script src="x.js"/>`, an empty frontmatter) is reported as a block and is
not parsed. A region is malformed when its start tag, its content or its end
tag is missing (an unclosed `<script>`, a frontmatter without its closing
`---`), or when it lies inside a syntax error of the framework grammar's
tree. A malformed region is not parsed, because its content can run to the
end of the file and hold the template. Navigation reports nothing for it and
nothing inside that syntax error, the file carries `parse_error: true` and a
parse failure, and the analyzers list the region in
`details.regions_not_analyzed`. A region whose parse exceeds the parse time
limit is not analyzed either: the analyzers list it with `parse timeout`, and
navigation reports its block with no declarations and `parse_error: true`.

**Structure.** `skeleton`, `symbols`, `symbols-batch` and `repo-outline`
report, in source order (an enclosing block before its content):

- Blocks. Each region element, each Vue top-level `<template>` and custom
  block, and each Astro data block is a `module`, named by its start tag as
  written, cut to its first line (`<script setup lang="ts">`; a frontmatter
  is `---`). In `skeleton` its range is the element; in `symbols` it is the
  start tag.
- Template structure. Each element of a Vue `<template>`, of Svelte markup
  and of an Astro template is an `element`, named by its tag as written
  (`div`, `Layout`, `svelte:head`), and each literal `id` value and each
  token of a literal `class` value is a `field`. In `symbols`, an element is
  a `class`, as in HTML. A dynamic attribute (`:class`, `v-bind:id`,
  `class={x}`, `class:list={…}`) is not reported, nor is any token of a value
  that holds an expression (`class="a {x}"`).
- Svelte snippets. Each `{#snippet name(…)}` is a `function`. Other
  template blocks (`{#if}`, `{#each}`, `{#await}`, `{#key}`, `v-if`, `v-for`,
  slots) are not declarations.
- Region declarations. Each well-formed script and style region of a
  supported language gives the declarations and symbols that a `.js`, `.jsx`,
  `.ts`, `.tsx`, `.css` or `.scss` file with the same code gives, at their
  places in the component file.

`parse_error: true` is set when the framework grammar's tree or any region's
tree holds a syntax error. `repo-outline` lists the file under `Vue`,
`Svelte` or `Astro`. `query symbol` reads `source`, `context_before` and
`context_after` from the component file. `callers`, `callees` and
`implementations` fail with `query type '<q>' needs a language server, and
act-lite has none configured for Vue files` (or Svelte, or Astro files).

**References and definition.** Every answer is a name match
(`"source": "tree-sitter"`). The rule depends on where the position is:

| Position | `references` | `definition` |
|---|---|---|
| In a script or style region of language L | The name matches of L in every region of L in the files of the same framework, and in every plain file of L in the workspace (`.ts` files for a TypeScript region). | The nearest declaration in the same files, by the rules for L. |
| In the template, outside an expression | HTML's rules (`id`, `class`, `href` and `data-*` values, end-tag names) in the files of the same framework. Script regions are not searched. | An `id` value is its own definition; any other position gives `No symbol found at <file>:<line>:<column>`. |
| In a template expression, or in a `<script>` or `<style>` that is not parsed | `symbol not found: <name> in <file>`, also when the text equals the name. | `No symbol found at <file>:<line>:<column>`. |

From a plain file (`.ts`, `.js`), `references` and `definition` do not read
component files, so the uses of a TypeScript export inside components are
found only from a component file. MCP `references` takes `symbol` and `file`:
in a component file it uses the first region symbol with that name, then the
first template symbol, else the first whole-word match in a script region,
else the first whole-word match in the reported template structure (not in a
template expression, a custom block, a template in another language or a parse
error).

**Code-health analyzers.** `analyze_patterns`, `analyze_hotspots` and
`analyze_clones` analyze the well-formed script and frontmatter regions in
JavaScript, JSX, TypeScript or TSX. They never analyze style regions or the
template. A component file counts once in `coverage.languages`, under `Vue`,
`Svelte` or `Astro`. Functions and metrics are those of the region's
language; the top-level code of a region (the body of `<script setup>`, of a
Svelte instance script or of an Astro frontmatter) is not a function, and
only the functions written in it are measured. A hotspot item covers all the
analyzed regions of its file. A clone candidate has its region's language:
a TypeScript function duplicated between a `.ts` file and a TypeScript region
of a component file is one class with `language` `TypeScript`, and a
JavaScript region never matches a TypeScript one. A component file with no
script region is analyzed with zero functions.

The `details` of the three analyzers always hold `regions_not_analyzed`,
`regions_not_analyzed_total` and `files_without_analyzed_code`:

```json
"regions_not_analyzed":[{"file":"Legacy.vue","range":"1:1-1:23","reason":"unsupported script language: coffee"},
                        {"file":"Unclosed.vue","range":"1:1-1:19","reason":"malformed region"}],
"regions_not_analyzed_total":2,
"files_without_analyzed_code":1
```

`regions_not_analyzed` has one entry per script or frontmatter region of an
in-scope component file that was not analyzed: `range` is the region's start
tag, and `reason` is `unsupported script language: <value as written>`,
`malformed region` or `parse timeout`. It holds at most 30 entries in
location order; `regions_not_analyzed_total` gives the full count. Style
regions and Astro data blocks are never listed. A malformed region also gives
the file a parse failure, so the result is incomplete. A region in an
unsupported language does not make the result incomplete, as a file in an
unsupported language does not. A component file whose script regions are all
in unsupported languages holds no code the analyzers read: it is not counted
in `coverage.analyzed_files`, it is counted in `files_without_analyzed_code`,
and for the status rules it is a file in an unsupported language, so a scope
of only such files is `unsupported`.

**Limits.**

- Template expressions. Code in templates is not parsed as JavaScript or
  TypeScript: Vue `{{ … }}` and directive values (`v-if`, `v-for`, `:prop`,
  `@event`), Svelte `{…}`, block tags and event handlers (`on:click={…}`,
  `onclick={…}`), and Astro `{…}` in the template and in attributes. It is
  not in `skeleton` or `symbols`, it is not measured by `patterns` or
  `hotspots` (an arrow function in `on:click={() => …}` is not a function),
  and it is not a clone candidate. `references` and `definition` at a
  position in it fail, as the table above says.
- Template-to-script references. A name used in a template is not linked to
  its declaration in a script region: `references` from a script region does
  not list template uses, and a template position never resolves into a
  script region. A component tag (`<Layout>`, `<Comp>`) is an element named
  by its tag, not resolved to the imported component.
- Generated bindings. act-lite reports the code as written, not what a
  framework compiler generates:

  | Framework | Construct | What act-lite reports |
  |---|---|---|
  | Vue | `defineProps`, `defineEmits`, `defineModel`, `defineExpose`, `withDefaults` | ordinary calls; `const props = defineProps<…>()` is a `variable` `props`, and the props are not declarations |
  | Vue | top-level bindings of `<script setup>` exposed to the template; the shared scope of `<script>` and `<script setup>` | each region is its own scope; nothing is reported as exposed |
  | Vue | Options API members (`data`, `methods`, `computed`) | an object literal, as in a `.js` or `.ts` file |
  | Svelte | `$:` reactive statements that assign an undeclared name | a labeled statement; the assigned name is not a declaration |
  | Svelte | `export let` props; the runes `$state`, `$derived`, `$props`, `$effect` | ordinary declarations and calls |
  | Svelte | `$store` auto-subscriptions | an identifier `$store`, not linked to `store` |
  | Astro | `Astro.props`, `Astro.request` and the other `Astro` globals; `interface Props` | ordinary member expressions and declarations |
  | all | the function that a framework compiles a `<script setup>` body, a Svelte instance script or an Astro frontmatter into | not a function |
  | Astro | a frontmatter that the Astro grammar ends early (for example at a regular expression that holds `"`) | a malformed region when the grammar's tree then holds an error; otherwise the region holds template text, and its parse errors show it |
  | Svelte | text with `&` that the Svelte grammar rejects | a parse failure; the regions outside the error are still analyzed |

- Cross-component dependencies. `graph`, `analyze_cycles`,
  `analyze_coupling` and `analyze_impact` do not support Vue, Svelte or
  Astro: they list the component files in `coverage.languages` with
  `supported: false`. Imports inside component scripts are not
  relationships, so a file that only components import has no dependent in
  `analyze_impact`. An import of a component file from a JavaScript or
  TypeScript file with its extension (`import Card from './Card.vue'`) is an
  edge with `to_analyzed: false`; without the extension (`'./Card'`) it is
  unresolved (`no file matches ./Card`). A region searches only the files of
  its own framework and the plain files of its language, so a TypeScript
  region of a `.vue` file does not find uses in `.svelte` or `.astro` files.

**Partial support.** These parts of a component file are not read as code:
template expressions; Vue templates with a `lang` other than `html`, and
custom blocks; script regions in an unsupported language; style regions in
an unsupported language; and `<script>` elements that are not regions (Vue
below the top level, Svelte inside markup such as `<svelte:head>`), whose
code passes to the page unread. Those `<script>` elements are not listed in
`regions_not_analyzed`, which covers component scripts only.

Examples, on the `Counter.vue` of the act-lite tests:

```bash
act-lite query skeleton Counter.vue      # blocks, template elements, region declarations
act-lite query references count --file Counter.vue --line 9 --column 7    # script uses only: 9:7, 11:19, 12:5
act-lite query references count --file Counter.vue --line 20 --column 31  # in {{ count }}: symbol not found
```

## Install

Install the latest release with one command:

```bash
curl -fsSL https://raw.githubusercontent.com/act101-ai/act-lite/main/install.sh | sh
```

The script detects your platform, downloads the archive, checks its SHA-256
checksum, and installs `act-lite` into `~/.local/bin`. It never uses `sudo`.

- `ACT_LITE_VERSION` installs a given release instead of the latest, for
  example `ACT_LITE_VERSION=v0.1.0`.
- `ACT_LITE_INSTALL_DIR` sets the install directory (default `~/.local/bin`).

```bash
curl -fsSL https://raw.githubusercontent.com/act101-ai/act-lite/main/install.sh \
  | ACT_LITE_VERSION=v0.1.0 ACT_LITE_INSTALL_DIR=/usr/local/bin sh
```

On Windows, run in PowerShell:

```powershell
irm https://raw.githubusercontent.com/act101-ai/act-lite/main/install.ps1 | iex
```

The script downloads the archive, checks its SHA-256 checksum, installs
`act-lite.exe` into `%LOCALAPPDATA%\Programs\act-lite\bin`, and adds that
directory to your user `PATH`. It needs no administrator rights. It reads
`ACT_LITE_VERSION` and `ACT_LITE_INSTALL_DIR` like `install.sh`:

```powershell
$env:ACT_LITE_VERSION = "v0.1.0"; irm https://raw.githubusercontent.com/act101-ai/act-lite/main/install.ps1 | iex
```

You can also install by hand from a release archive, or build from source
with `cargo build`.

### From a release

Download the archive for your platform and its `.sha256` file from the
[releases page](https://github.com/act101-ai/act-lite/releases):

- `act-lite-<version>-x86_64-unknown-linux-gnu.tar.gz`: Linux x86_64
- `act-lite-<version>-aarch64-unknown-linux-gnu.tar.gz`: Linux aarch64
- `act-lite-<version>-aarch64-apple-darwin.tar.gz`: macOS on Apple silicon
- `act-lite-<version>-x86_64-apple-darwin.tar.gz`: macOS on Intel
- `act-lite-<version>-x86_64-pc-windows-msvc.zip`: Windows x86_64

`<version>` is the release tag (for example `v0.1.0`) and `<target>` is one
of the four Linux and macOS names above. Check the archive, extract it, and
copy `act-lite` into a directory on your `PATH` (here `~/.local/bin`; add it
to `PATH` if it is not there):

```bash
shasum -a 256 -c act-lite-<version>-<target>.tar.gz.sha256
tar -xzf act-lite-<version>-<target>.tar.gz
mkdir -p ~/.local/bin
install -m 0755 act-lite-<version>-<target>/act-lite ~/.local/bin/
```

On Windows, in PowerShell, compare the checksum with the first field of the
`.sha256` file, extract the archive, and copy `act-lite.exe` into a directory
on your `PATH` (here the installer's directory; add it to your user `PATH` if
it is not there):

```powershell
(Get-FileHash act-lite-<version>-x86_64-pc-windows-msvc.zip).Hash
Get-Content act-lite-<version>-x86_64-pc-windows-msvc.zip.sha256
Expand-Archive act-lite-<version>-x86_64-pc-windows-msvc.zip .
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\Programs\act-lite\bin"
Copy-Item act-lite-<version>-x86_64-pc-windows-msvc\act-lite.exe "$env:LOCALAPPDATA\Programs\act-lite\bin\"
```

### Platforms

- Linux x86_64 and aarch64 with glibc 2.31 or later (Ubuntu 20.04, Debian 11
  and later).
- macOS 11 or later, on Apple silicon and Intel.
- Windows 10 and 11 on x86_64.

### From source

Rust 1.90 or later:

```bash
cargo build --release -p act-lite-cli
# binary: target/release/act-lite
```

## `act-lite query`

```bash
act-lite query skeleton src/main.rs                 # declarations without bodies
act-lite query symbols src/main.rs                  # every symbol with kind and range
act-lite query symbol main --file src/main.rs       # one symbol
act-lite query symbols-batch --files a.ts,b.ts --kinds function
act-lite query repo-outline --depth 2 --max-files 200 --include '*.rs'
act-lite query definition add --file src/use.ts --line 3 --column 15
act-lite query references add --file src/lib.ts --line 1 --column 17
act-lite query callers add --file src/lib.ts        # needs a language server
act-lite query callees add --file src/lib.ts        # needs a language server
act-lite query implementations Shape --file src/shape.ts  # needs a language server
```

Global flags:

- `--format json|text` — compact JSON (default) or indented JSON.
- `--workspace <dir>` — the workspace root (default: the current directory).
  A relative file path resolves against it, not the current directory. The
  `references` fallback searches the files of the same language under it
  (JSON and JSONC share one search, below).
- `--disable-lsp` (or `ACT_LITE_DISABLE_LSP=1`) — never start a language server.

`ACT_LITE_DISABLE_LSP` and `ACT_LITE_INSTALL_LSP` take `1`, `true`, `yes`,
`on`, `y` or `t` (any case) as on, and `0`, `false`, `no`, `off`, `n` or `f`
as off.

`references` uses a language server when one is available. Without one it
falls back to a name-level tree-sitter search over files of the same
language, and the output says so with `"source": "tree-sitter"`. `callers`,
`callees` and `implementations` need a language server; when it is missing,
the error names the server binary, its install command and its homepage.

act-lite installs a language server only when `ACT_LITE_INSTALL_LSP=1` is
set. Then a query that would use a missing server runs the server's install
command (below) through `sh -c`; after 10 minutes it kills the shell and
every process the shell started. When the install fails, the hint says that
the command ran and why the server is still unavailable; the next `act-lite`
command or MCP server process runs the install again. Without
`ACT_LITE_INSTALL_LSP=1`, act-lite runs nothing: install the server yourself
and put it on your `PATH`.

Once per session — one `act-lite` command, or one `act-lite mcp serve`
process — the first `references` answer that falls back because its server
is not installed carries a hint with the server binary, its install command
and its homepage. The CLI prints it as one `hint:` line on stderr and leaves
the JSON unchanged; the MCP server adds it to the tool result, after the
name-level note that every fallback result carries. With
`--disable-lsp` or `ACT_LITE_DISABLE_LSP=1` there is no install hint.

| Server | Languages | Install command | Homepage |
| --- | --- | --- | --- |
| `typescript-language-server` | TypeScript, TSX, JavaScript, JSX | `npm install -g typescript-language-server typescript` | [typescript-language-server](https://github.com/typescript-language-server/typescript-language-server) |
| `OmniSharp` | C# | `brew install omnisharp-roslyn` | [omnisharp-roslyn](https://github.com/OmniSharp/omnisharp-roslyn) |
| `pyright-langserver` | Python | `pip install pyright` | [pyright](https://github.com/microsoft/pyright) |
| `rust-analyzer` | Rust | `rustup component add rust-analyzer` | [rust-analyzer](https://rust-analyzer.github.io) |
| `gopls` | Go | `go install golang.org/x/tools/gopls@latest` | [gopls](https://pkg.go.dev/golang.org/x/tools/gopls) |
| `elixir-ls` | Elixir | `brew install elixir-ls` | [elixir-ls](https://github.com/elixir-lsp/elixir-ls) |
| `jdtls` | Java | `brew install jdtls` | [eclipse.jdt.ls](https://github.com/eclipse-jdtls/eclipse.jdt.ls) |
| `kotlin-language-server` | Kotlin | `brew install kotlin-language-server` | [kotlin-language-server](https://github.com/fwcd/kotlin-language-server) |
| `clangd` | C, C++ | `brew install llvm` | [clangd](https://clangd.llvm.org) |
| `ruby-lsp` | Ruby | `gem install ruby-lsp` | [ruby-lsp](https://github.com/Shopify/ruby-lsp) |
| `sqls` | SQL | `go install github.com/sqls-server/sqls@latest` | [sqls](https://github.com/sqls-server/sqls) |
| `intelephense` | PHP | `npm install -g intelephense` | [intelephense](https://intelephense.com) |
| `metals` | Scala | `cs install metals` | [metals](https://scalameta.org/metals) |
| `sourcekit-lsp` | Swift | `xcode-select --install` | [sourcekit-lsp](https://github.com/swiftlang/sourcekit-lsp) |
| `dart` | Dart | `brew install dart` | [dart](https://dart.dev/get-dart) |

Without a language server, queries match a symbol by name, not by scope: they
use the nearest declaration with that name, and YAML and JSON keys with the
same name merge.

The `references` and `definition` walks read the files of one language, except
JSON and JSONC: from a `.jsonc` or `.code-workspace` file they read JSON and
JSONC files; from a JSON file, or from a JSONC file recognized by its name
(such as `tsconfig.json`), they read JSON files and the JSONC files recognized
by name only. The `references` walk skips every path component that starts with
`.`, so `.eslintrc.json`, `.devcontainer.json`, `.devcontainer/…` and
`.Rprofile` are never listed from another file; `definition` and `repo-outline`
see them.

For the ten added languages every `references` answer is a name match
(`"source": "tree-sitter"`), and none of them has a language server:
`callers`, `callees` and `implementations` fail for them, and `status` lists no
server for them.

Language server limitations:

- `kotlin-language-server` 1.3.13: `references` omit the declaration, even
  though act-lite asks for it.
- `elixir-ls` 0.30: `callees` report each callee in the caller's file, not in
  the file that defines it.

These language servers were not installed on the machine where the
language-server tests ran, so they are untested:

- `OmniSharp` (C#): the .NET SDK was not installed.
- `gopls` (Go) and `sqls` (SQL): the Go toolchain was not installed.
- `ruby-lsp` (Ruby): the only Ruby was 2.6; `ruby-lsp` needs 3.0 or later.
- `metals` (Scala): Coursier, sbt, Scala and a Java runtime were not installed.
- `dart` (Dart): the Dart SDK was not installed.

`repo-outline` skips `.git`, `target` and `node_modules`. When `--max-files`
cuts the list, the output says `"truncated": true`. `repo-outline` counts every
recognized file against `--max-files`, so the files of the added languages
(`.svg`, `.xml`, `Makefile`, and others) use part of the budget: a truncated
outline of a repository that has them lists fewer of its other files.

## `act-lite mcp serve`

```bash
act-lite mcp serve                    # workspace: nearest git root, else the current directory
act-lite --workspace /path/to/repo mcp serve
```

The server exposes fifteen tools: `status`, `skeleton`, `symbols`,
`symbols_batch`, `repo_outline`, `references`, `callers`, `definition`, the
code-health analyzers `analyze_patterns`, `analyze_hotspots` and
`analyze_clones` (see [Code-health analyzers](#code-health-analyzers)), and
the dependency analyzers `graph`, `analyze_cycles`, `analyze_coupling` and
`analyze_impact` (see [Dependency analyzers](#dependency-analyzers)).
`status` lists the 43 languages and, for each language server, whether it is
`ready` or `not_installed`. MCP `skeleton` omits `import` entries for every
language. It keeps `include` entries: C and C++ `#include`, Make `include`,
CMake `include()` and `add_subdirectory()`, R `source()` and Julia
`include()`. `act-lite query skeleton` and `symbols-batch` list both.

**Analyzer tools.** Each analyzer tool (`graph` and the `analyze_*` tools) returns the same JSON
as its `act-lite analyze` command (see [`act-lite analyze`](#act-lite-analyze)):
for the same workspace root, language-server setting and parameters, the first
content block, parsed, equals the command's stdout, parsed. The tool
parameters follow one rule: a parameter `snake_case` is the flag
`--kebab-case`, an array is a repeatable flag, a boolean (default `false`) is a
presence flag, and `paths` is the positional arguments. `--workspace`,
`--format` and `--disable-lsp` are fixed when the server starts. An array can
also be sent as a string that holds a JSON array, and `limit` and `max_depth` as a numeric
string. A request error is a JSON-RPC `invalid_params` error (-32602) with the
command's message; an internal failure is `internal_error` (-32603). A
cancelled request stops its analysis and gets no response.

The second content block is a hint, and is not part of the result. When
`truncated` is `true`, it gives `total` and names the parameters that narrow
the result: `paths`, `include`, `exclude` and `limit`; for `graph` and
`analyze_impact` also `focus`, and `max_depth` when the request has a focus.
When `excluded` or
`incomplete` has a list cut at 100 entries, it says so and gives that object's
`counts`. Otherwise it gives the analyzer's usual next step. The first block
is always the JSON result alone.

## `act-lite analyze`

```bash
act-lite analyze <analyzer> [PATH]... [OPTIONS]
act-lite --workspace /path/to/repo analyze <analyzer> src --include-tests --limit 20
```

The command prints one JSON object, the result described under
[Analysis results](#analysis-results), and nothing else. The workspace root is
`--workspace`, else the current directory.

**Names.** An analyzer's command is its MCP tool name without the `analyze_`
prefix (`graph` has none), with `_` changed to `-`; the `analysis` value in the result is the
command name. A tool parameter `snake_case` is the flag `--kebab-case`, an
array is a repeatable flag, and a boolean is a presence flag. `paths` is the
positional arguments.

| MCP tool | Command | `analysis` |
|---|---|---|
| `analyze_patterns` | `act-lite analyze patterns` | `patterns` |
| `analyze_hotspots` | `act-lite analyze hotspots` | `hotspots` |
| `analyze_clones` | `act-lite analyze clones` | `clones` |
| `graph` | `act-lite analyze graph` | `graph` |
| `analyze_cycles` | `act-lite analyze cycles` | `cycles` |
| `analyze_coupling` | `act-lite analyze coupling` | `coupling` |
| `analyze_impact` | `act-lite analyze impact` | `impact` |

**Shared parameters.** Every analyzer takes these:

| Option | Default | Meaning |
|---|---|---|
| `[PATH]...` | the workspace root | Files or directories to analyze. A relative path resolves against the workspace root, not the current directory. Each path must exist and be inside the root. |
| `--include <GLOB>` | none | Repeatable. When given, a file must match at least one glob. |
| `--exclude <GLOB>` | none | Repeatable. A file that matches any glob is left out, and is not reported. |
| `--include-tests` | off | Analyze test files and embedded test code. |
| `--include-generated` | off | Analyze generated files and directories. |
| `--include-vendored` | off | Analyze vendored directories. |
| `--include-ignored` | off | Analyze ignored paths. |
| `--limit <N>` | 100 | The most findings returned, 0 to 1000. |

**Glob syntax.** A glob is matched against the workspace-relative path of a
file, with `/` separators. `*` matches any characters except `/`. `?` matches
one character except `/`. `**` as a whole path component matches zero or more
components. Every other character matches itself, case-sensitively. There are
no character classes, and a pattern that ends in `/` matches no file. A
pattern without `/` matches the file name at any depth: `*.rs` matches `a.rs`
and `src/x/a.rs`. A pattern with `/` matches the whole path: `src/**/x.rs`
matches `src/x.rs` and `src/a/b/x.rs`, and not `src/ax.rs`.

**Exit status.** A result exits 0, whatever its `status`. A request error
exits 1 and prints one line to stderr:
`{"error":{"message":"<message>","chain":[]}}` (under `--format text`,
`Error: <message>`). An argument that clap rejects, such as `--limit abc`,
exits 2.

| Request error | Message |
|---|---|
| A path does not exist | the not-found text |
| A path is outside the workspace root, after symlinks and `..` are resolved | `path must be inside the workspace root: <path>` |
| `--limit` is above 1000 | `limit must be between 0 and 1000, got <n>` |
| No recognized file in a supported language is left in scope | `no files to analyze in the requested scope: <t> excluded as tests, <g> as generated, <v> as vendored, <i> as ignored; <f> left out by include or exclude; <u> unrecognized. Re-run with the matching include option (tests, generated, vendored, ignored).` |
| An internal failure | `<analysis> failed: <cause>` |

The paths are checked in order, and the first that fails is reported.

**Narrowing a truncated result.** `truncated` is `true` when `total` is more
than the number of findings returned. Narrow the request with `PATH`
arguments, `--include` and `--exclude` (for `graph` and `impact` also
`--focus` and `--max-depth`), or change `--limit`. `--limit 0`
returns the counts only. When `excluded.truncated` or `incomplete.truncated`
is `true`, a list was cut at 100 entries and its `counts` hold the totals.

**Cancellation.** `analyze` installs no signal handler. SIGINT, SIGTERM and
SIGHUP end the process with their default behavior, and the exit status is the
signal's (a shell shows 130 for SIGINT). The result is written only after the
analysis finishes, so an interrupted run prints nothing to stdout. An analysis
writes no file, so nothing needs clean-up. A closed stdout exits 141.

## Analysis results

Every analyzer returns one JSON object. These top-level keys are always
present, in this order, including empty lists and zero counts:

| Key | Meaning |
|---|---|
| `analysis` | The analyzer name, for example `patterns`. |
| `status` | `findings`, `no_findings`, `unsupported` or `incomplete` (below). |
| `complete` | `true` if and only if every count in `incomplete.counts` is 0. |
| `findings` | The returned findings, in the order below, cut to `limit`. |
| `total` | The number of findings before the cut. |
| `limit` | The effective limit. |
| `truncated` | `true` if and only if `total` is more than the length of `findings`. |
| `coverage` | `analyzed_files`; `languages`, a list of `{ "language", "files", "supported" }`; `unrecognized_files`. |
| `excluded` | `tests`, `generated`, `vendored`, `ignored` (lists of `{ "path", "range"? }`), `counts` (the same four keys), `truncated`. |
| `incomplete` | `skipped_files`, `parse_failures`, `unresolved`, `limits_hit` (lists), `counts` (the same four keys, and `failed_inputs` for the dependency analyzers), `truncated`. |
| `evidence` | `sources` (list of strings), `language_servers` (list). |

An analyzer can add one more top-level key, `details` (an object), for
example a ranking formula and its weights. It holds no per-file data.

**Status.** The status is derived from the other keys. The rules are checked
in this order:

1. `unsupported`: `total` is 0, `complete` is `true`, and
   `coverage.analyzed_files` is 0. Every recognized file in scope is in a
   language the analyzer does not support, and no file in a supported
   language was removed by a file-level step (`--include` or `--exclude`, or
   exclusion as a test file, a generated file name or a generated header).
   When such a file was removed, the request is the empty-scope error, which
   names the include options. Example: `analyze patterns Cargo.toml`.
2. `findings`: `total` is 1 or more, whether `complete` is `true` or `false`.
   With `complete: false`, more findings can exist in the missing evidence.
3. `incomplete`: `total` is 0 and `complete` is `false`.
4. `no_findings`: `total` is 0, `complete` is `true`, and
   `coverage.analyzed_files` is 1 or more.

Missing evidence is never a clean result: `no_findings` requires complete
evidence. Files in an unsupported language beside supported files do not make
a result incomplete; they appear in `coverage.languages` with
`supported: false`.

**Incomplete evidence.**

- `skipped_files`: `{ "file", "kind", "reason" }`. `kind` is `size_limit`,
  `not_utf8`, `unreadable`, `symlink_outside_workspace` or `walk_error`.
- `parse_failures`: `{ "file", "range" }`, the first syntax error in the
  file. The file is still analyzed on the recovered tree.
- `unresolved`: `{ "file", "range", "kind", "target", "reason" }`, a
  relationship that the analysis needs and could not resolve.
- `limits_hit`: `{ "limit", "value", "detail" }`, an analysis bound (a
  request parameter) that stopped the analysis early.
- `counts.failed_inputs` (dependency analyzers only, no list): the number of
  resolution inputs that could not be read or parsed, over every input read,
  also those past the entries listed in `details.resolution_inputs`.

**Locations.** `file` and `path` are relative to the workspace root, with `/`
separators and no leading `./`. A directory ends with `/`; the root is `"."`.
An invalid UTF-8 sequence in a name is written as U+FFFD. `range` is
`"L:C-L:C"`: lines are 1-indexed, columns are 1-indexed UTF-8 byte offsets,
the start is inclusive and the end is exclusive. An item that concerns a whole
file has no `range`.

**Order.** Every list has one total order, so the same request on the same
files gives byte-identical output.

- Paths compare as byte strings: `a-b/x.rs` sorts before `a/b.rs`.
- Location order: `file`, then start line, start column, end line, end
  column. An item without `range` sorts first.
- `findings`: location order, unless the analyzer defines a rank (for example
  a score, descending), with location order to break ties. Each analyzer
  names a last key that makes the order total.
- `coverage.languages` and `evidence.language_servers`: by `language`.
  `excluded` lists: by `path`, then `range`. `skipped_files`: by `file`, then
  `kind`. `parse_failures`: by `file`. `unresolved`: by `file`, `range`,
  `kind`, then `target`. `limits_hit`: by `limit`, then `value`.
  `evidence.sources`: byte order.
- A non-integer number is rounded half to even to 3 decimal places and has no
  trailing zeros. An integral value is an integer.

**Bounds.** `limit` is 0 to 1000 (default 100). Another value is an error:
`limit must be between 0 and 1000, got <n>`. `limit: 0` returns only the
counts. Each list in `excluded` and `incomplete` holds at most 100 entries;
`counts` gives the full totals, and that object's `truncated` is `true` when
a list was cut. A list inside a finding or inside `details` has a fixed
maximum and a sibling integer `<name>_total` with its full length. To narrow a
result, give paths, `--include`, `--exclude` or a smaller `--limit`.

**Evidence.** `evidence.sources` lists every instrument that produced part of
the result: `"tree-sitter"`, or `"lsp:<binary>"` (for example
`"lsp:rust-analyzer"`). It is sorted, has no duplicates, and is `[]` when no
file was analyzed. When it has more than one value, every finding and every
analyzer-specific relationship object (for example a dependency edge)
carries `"source"` with one value from the list. With a single source, items
omit `source`. `evidence.language_servers` has one
`{ "language", "server", "state", "reason"? }` entry per language whose server
the analyzer can use; `state` is `used`, `disabled`, `not_installed` or
`failed` (with `reason`). An analyzer that uses no language server has `[]`.

## Code-health analyzers

Three analyzers measure code health: `analyze_patterns`
(`act-lite analyze patterns`), `analyze_hotspots`
(`act-lite analyze hotspots`) and `analyze_clones`
(`act-lite analyze clones`). Each returns the result described under
[Analysis results](#analysis-results), with `details` always present.

**Languages.** The three analyzers support 26 programming languages: Astro,
Bash, C, C++, C#, Dart, Elixir, Go, Java, JavaScript, JSX, Julia, Kotlin, Lua,
PHP, Python, R, Ruby, Rust, Scala, Svelte, Swift, TSX, TypeScript, Vue and Zig.
They do not support the 17 data, schema and markup formats: CMake, CSS,
Dockerfile, GraphQL, HCL/Terraform, HTML, JSON, JSONC, Make, Markdown, Nix, Protocol
Buffers, SCSS, SQL, TOML, XML and YAML. Those files are listed in `coverage.languages` with
`supported: false`; a scope that holds only such files gives `unsupported`, and
a mixed scope is not made incomplete by them. A Bash function declares no
parameters (it reads `$1`, `$2`, …), so for Bash `parameters` is `null`, the
`long_parameter_list` rule is never evaluated, and `patterns` says so in
`details.not_applicable`.

**Functions.** `patterns` and `hotspots` measure functions. A function is a
function construct of its language that has a body: named functions, methods,
constructors, accessors, and anonymous functions (lambdas, closures, Ruby
blocks). A declaration without a body (a C prototype, a Java interface method,
a Rust trait method signature) is not a function. A function nested in another
is a separate function, and each function is measured on its own body: its
code minus the functions nested in it. Top-level code outside any function (a
script body, a module's statements) is not measured, so a script with no
function gives `no_findings`; `details.functions` says how many functions were
measured. `function` is the function's name, or `null` for an anonymous
function; `range` is the function's own range. Blocks passed to calls (Ruby
`do … end`, Kotlin trailing lambdas) are functions, with `"function": null`.
Each clause of an Elixir multi-clause `def` is a separate function.
Zig functions are `fn` declarations with a body; a `test` block is a function
only with `--include-tests`. R functions are `function(…)` and `\(…)`
definitions, named by the `<-`, `=` or `<<-` assignment whose right side they
are, else `null`. Julia functions are long-form and short-form definitions
(`f(x) = …`, also with a `::T` return type or a `where` clause), macros,
anonymous `function (x) … end` and `x -> …` functions, and `do` blocks;
`function f end` is not a function.

**Metrics.**

| Metric | Definition |
|---|---|
| `lines` | The lines on which a token of the function's own body (its header included) starts, ends or spans. Blank lines, comment-only lines and lines that hold only nested-function code do not count. A multi-line string counts every line it spans, except a Python docstring, whose lines do not count. |
| `nesting` | The deepest chain of nesting constructs (if, multi-way, loop, try) in the function's own body. An `if` in the else position of another `if` does not add a level. Arms, handlers, conditional expressions and logical operators do not nest. |
| `complexity` | Cyclomatic complexity: 1 + the decision points in the function's own body. Each if and else-if, each arm that is not a default arm, each loop, each exception handler, each conditional expression and each logical-operator occurrence (`&&`, `\|\|`, `and`, `or`, `??` and their language forms) is one decision point. |
| `parameters` | The declared parameters. A receiver (`self`, `this`, a Go method receiver) does not count; a destructured parameter, a parameter with a default value and a variadic parameter each count 1. `null` for Bash. |

Constructs not modeled: Python comprehension `for` and `if` clauses and the
compound logical assignments `&&=`, `||=`, `??=` are not decision points.
Scala placeholder lambdas (`_ + 1`) and partial-function literals are not
functions; their code belongs to the enclosing function. A multi-label case
counts by the grammar's shape: C# `case 1: case 2:` is two decision points,
Java `case 1, 2 ->` is one. An Elixir `rescue` block and a Scala `catch`
clause count once each, whatever the number of clauses in them. Loops without
a condition (Rust `loop`, Go `for {}`) count as one decision point, like every
loop. An exhaustive multi-way construct with no default arm (a Rust `match`, a
Kotlin `when` on a sealed type) counts every arm, one more than McCabe's
n − 1. Dart collection `if` and `for` elements, Elixir `with … else` clauses,
optional chaining (`?.`) and C# `and` / `or` patterns are not decision points.
Zig `try` and `orelse`, R `ifelse()`, `switch()` and `tryCatch()` calls, and
Julia comprehension `for` and `if` clauses are not decision points.

**`analyze_patterns`.** A rule is exceeded when the metric is strictly greater
than its threshold. The thresholds are fixed:

| `rule` | `metric` | `threshold` |
|---|---|---|
| `oversized_function` | `lines` | 50 |
| `deep_nesting` | `nesting` | 4 |
| `excessive_branching` | `complexity` | 10 |
| `long_parameter_list` | `parameters` | 5 |

There is one finding per function per exceeded rule: `file`, `range`, `rule`,
`function`, `metric`, `value`, `threshold`, and `metrics` with all four values
of the function. Findings are in location order, then by `rule`. `details`
gives `thresholds`, `counts_by_rule` (the findings per rule before the
`limit` cut), `functions`, and `not_applicable` (one entry per supported
language with a rule that does not apply: Bash, `long_parameter_list`). The
analyzer has exactly these four rules: it does not check language-version
upgrades, deprecated APIs or porting readiness. A finding states a measured
value over a fixed threshold, not a verdict.

**`analyze_hotspots`.** For each function, score = complexity × lines; for
each file, score = the sum of its functions' scores. Each analyzed file with at
least one function is one item: `file` (no `range`), `score`, `functions`,
`complexity` and `lines` (the sums the score uses), and `top_functions`, at
most 5 functions by score (each with `function`, `range`, `score` and its four
metrics), with `top_functions_total`. Items are ranked by `score`, highest
first, then by path. A file without a function is not an item, so
`no_findings` means that no analyzed file has a function. `details` states the
formula and the definitions of its inputs, and `dependency_information` is
`false`: the ranking uses no dependency data. A hotspot is a place to start
investigating, not a verdict.

**`analyze_clones`.** A clone class is a set of two or more syntax subtrees in
one language with the same normalized form.

- *Exact* matching compares the syntax tree, ignoring formatting and comments.
- *Renamed* matching also renames identifiers consistently by first appearance
  (the same name maps to the same placeholder inside a subtree, different
  names to different placeholders) and abstracts each string, character,
  numeric and symbol literal; `true`, `false`, `null`, `nil` and `None` are
  kept. A class is `exact` when all members have the same exact form, else
  `renamed`, with `variants` the number of exact forms.
- The literal kinds abstracted are, per language: Bash `string`, `raw_string`,
  `ansi_c_string`, `translated_string`, `number`; C and C++ `string_literal`,
  `raw_string_literal` (C++), `concatenated_string`, `char_literal`,
  `number_literal`, `user_defined_literal` (C++); C# `string_literal`,
  `verbatim_string_literal`, `raw_string_literal`,
  `interpolated_string_expression`, `character_literal`, `integer_literal`,
  `real_literal`; Dart `string_literal`, `symbol_literal`,
  `decimal_integer_literal`, `hex_integer_literal`,
  `decimal_floating_point_literal`; Elixir `string`, `charlist`, `sigil`,
  `char`, `integer`, `float`, `atom`, `quoted_atom`; Go
  `interpreted_string_literal`, `raw_string_literal`, `rune_literal`,
  `int_literal`, `float_literal`, `imaginary_literal`; Java `string_literal`,
  `character_literal`, `decimal_integer_literal`, `hex_integer_literal`,
  `octal_integer_literal`, `binary_integer_literal`,
  `decimal_floating_point_literal`, `hex_floating_point_literal`; JavaScript,
  JSX, TypeScript and TSX `string`, `template_string`, `number`, `regex`;
  Julia `string_literal`, `prefixed_string_literal`, `command_literal`,
  `prefixed_command_literal`, `character_literal`, `integer_literal`,
  `float_literal`; Kotlin `string_literal`, `character_literal`, `integer_literal`,
  `long_literal`, `hex_literal`, `bin_literal`, `unsigned_literal`,
  `real_literal`; Lua `string`, `number`; PHP `string`, `encapsed_string`,
  `heredoc`, `nowdoc`, `integer`, `float`; Python `string`,
  `concatenated_string`, `integer`, `float`; R `string`, `integer`, `float`,
  `complex`; Ruby `string`, `chained_string`,
  `heredoc_body`, `character`, `simple_symbol`, `delimited_symbol`,
  `hash_key_symbol`, `regex`, `integer`, `float`, `rational`, `complex`; Rust
  `string_literal`, `raw_string_literal`, `char_literal`, `integer_literal`,
  `float_literal`; Scala `string`, `interpolated_string`,
  `character_literal`, `integer_literal`, `floating_point_literal`; Swift
  `line_string_literal`, `multi_line_string_literal`, `raw_string_literal`,
  `regex_literal`, `integer_literal`, `hex_literal`, `oct_literal`,
  `bin_literal`, `real_literal`; Zig `string`, `multiline_string`,
  `character`, `integer`, `float`. A string with an embedded expression is not
  abstracted; its identifiers are renamed.
- A candidate has at least 50 tokens of its normalized form (a literal counts
  1). The file's root node and subtrees that hold a syntax error are not
  candidates.
- Only the outermost duplication is reported: a class whose every member lies
  inside a member of a reported class is not reported again. When two
  functions are clones, their bodies and statements are not listed again.
- Members in different languages never match. JavaScript and JSX are
  different languages, and so are TypeScript and TSX: byte-identical code in
  a `.js` and a `.jsx` file is no clone.
- A finding gives the first member's `file` and `range`, `kind`, `language`,
  `tokens` (the normalized size), `members` (at most 20, each with `file`,
  `range` and `variant`) with `members_total`, and `variants`. The largest
  duplication comes first: `tokens`, then `members_total`, highest first.
- `focus` (`--focus <PATH>`, repeatable): report only the classes that have a
  member in a file at or below a focus path. Classes are still built from the
  whole scope, so a change is compared with the rest of the repository; with
  `focus`, the members in focus files are listed first. A focus path must
  exist, be inside the workspace root and be at or below a `PATH` argument
  (`focus path is not inside the requested paths: <path>`); it is checked
  after the paths and `--limit`. `details.focus_not_analyzed` lists the focus
  paths under which no file was analyzed.

Not reported: two subtrees that differ by an inserted, removed or reordered
statement, however similar they look; and a run of statements that is
duplicated but is not the whole of one syntax node on both sides.

A clone class shows that code has the same syntax tree, apart from formatting, comments and, for renamed clones, identifier names and literal values. It does not show that the members behave the same, that they can share one function, or that extracting them is safe.

**Bounds.** These analyzers read every in-scope file of up to 8 MiB and have
no hard time or memory cap; cancel a run to bound its time. They have no
analysis bound that stops early, so `incomplete.limits_hit` is always empty.
They use no language server: `evidence` is
`{"sources":["tree-sitter"],"language_servers":[]}`.

## Dependency analyzers

Four analyzers read the file dependencies of a repository: `graph`
(`act-lite analyze graph`), `analyze_cycles` (`act-lite analyze cycles`),
`analyze_coupling` (`act-lite analyze coupling`) and `analyze_impact`
(`act-lite analyze impact`). Each returns the result described under
[Analysis results](#analysis-results), with `details` always present. They
report which files import which other files, with the import statements as
evidence. They do not report which symbols a file uses.

**Languages.** The four analyzers support seven languages, in four families:
JS/TS (JavaScript, JSX, TypeScript, TSX), Python, Go and Rust. The other 36
languages are listed in `coverage.languages` with `supported: false`; a scope
that holds only such files gives `unsupported`, and a mixed scope is not made
incomplete by them. A language gets dependency resolution when its import
construct names a file, or a package directory of files, by a rule that its
language or toolchain documentation fixes and that act-lite can apply from the
files in the repository, without compiler flags, build-system evaluation or
the network.

| Language | Relationship constructs | Static file rule | Supported | Reason when not supported |
|---|---|---|---|---|
| JavaScript | `import`, `export … from`, `import()`, `require()` | yes | yes | — |
| JSX | `import`, `export … from`, `import()`, `require()` | yes | yes | — |
| TypeScript | `import`, `export … from`, `import()`, `require()` | yes | yes | — |
| TSX | `import`, `export … from`, `import()`, `require()` | yes | yes | — |
| Python | `import`, `from … import` | yes | yes | — |
| Go | `import` | yes | yes | — |
| Rust | `mod`, `use`, `extern crate`, `include!` | yes | yes | — |
| Dart | `import`/`export` URIs | relative URIs yes; `package:` needs `.dart_tool/package_config.json`, which a tool generates | no | Later candidate: user value below the seven. |
| Ruby | `require_relative` (relative to the file), `require` (`$LOAD_PATH` at run time) | `require_relative` only | no | Later candidate; `require` has no static rule. |
| Bash | `source`, `.` | no: the path is relative to the shell's working directory or `PATH` at run time | no | No static rule. |
| C | `#include "…"`, `#include <…>` | no: search paths come from compiler flags | no | Needs build-system input. |
| C++ | `#include "…"`, `#include <…>` | no: search paths come from compiler flags | no | Needs build-system input. |
| C# | `using` | no: names a namespace, not a file | no | Not a file relationship. |
| Java | `import` | no: names a type or package; files of one package use each other without an import; source roots come from the build tool | no | Not a file relationship without build input. |
| Kotlin | `import` | no: names a type or package; files of one package use each other without an import; source roots come from the build tool | no | Not a file relationship without build input. |
| Scala | `import` | no: names a type or package; files of one package use each other without an import; source roots come from the build tool | no | Not a file relationship without build input. |
| Swift | `import` | no: names a module (a build target); files of one module see each other | no | Not a file relationship. |
| PHP | `use`, `require`/`include` | no: `use` names a namespace (autoload maps it through `composer.json`); `require` paths are often computed | no | Needs Composer autoload configuration. |
| Elixir | `alias`, `import`, `use`, `require` | no: names modules; the build compiles every file | no | Not a file relationship. |
| Lua | `require` | no: searched through `package.path` at run time | no | No static rule. |
| CSS | `@import`, `@use`, `@forward` | CSS relative URLs yes; Sass load paths come from configuration | no | Later candidate: data and style formats are outside the supported set. |
| SCSS | `@import`, `@use`, `@forward` | CSS relative URLs yes; Sass load paths come from configuration | no | Later candidate: data and style formats are outside the supported set. |
| HCL/Terraform | module `source = "./…"` | yes for local paths (a directory) | no | Later candidate (directory targets). |
| HTML | `<script src>`, `<link href>` | no: URLs resolve against a server root | no | Not a file relationship. |
| Dockerfile | `FROM`, `COPY` | no: image names and build-context paths | no | Not a code dependency. |
| JSON | none in the format (links and `$ref` are conventions of other tools) | — | no | No relationship construct. |
| YAML | none in the format (links and `$ref` are conventions of other tools) | — | no | No relationship construct. |
| TOML | none in the format (links and `$ref` are conventions of other tools) | — | no | No relationship construct. |
| Markdown | none in the format (links and `$ref` are conventions of other tools) | — | no | No relationship construct. |
| SQL | none in the format (links and `$ref` are conventions of other tools) | — | no | No relationship construct. |
| JSONC | none in the format | — | no | No relationship construct modeled. |
| XML | none (no build-system semantics for XML) | — | no | No relationship construct modeled. |
| GraphQL | none in the specification | — | no | No relationship construct. |
| Protocol Buffers | `import "x.proto"` | no: resolved against `--proto_path` flags | no | Needs build input. |
| Make | `include` | no: relative to make's working directory and `-I` | no | Needs build input. |
| CMake | `include()`, `add_subdirectory()` | partly: `add_subdirectory` is relative to the current source directory; `include()` searches `CMAKE_MODULE_PATH` | no | Later candidate (`add_subdirectory`); `include()` needs configuration evaluation. |
| Zig | `@import("x.zig")` | yes for a path literal (relative to the file); package names come from `build.zig` | no | Later candidate. |
| R | `source()`, `library()` | no: `source` is relative to the working directory; `library` names packages | no | No static rule. |
| Julia | `include("x.jl")`, `using`, `import` | `include` yes (relative to the file); `using` names packages | no | Later candidate. |
| Nix | `import ./x.nix`, `<nixpkgs>` | yes for a path literal; `<…>` uses `NIX_PATH` | no | Later candidate. |
| Vue | `import`, `export … from`, `import()` and `require()` inside script regions | yes | no | Later candidate: dependencies between component files are outside the initial component support. |
| Svelte | `import`, `export … from`, `import()` and `require()` inside script regions | yes | no | Later candidate: dependencies between component files are outside the initial component support. |
| Astro | `import`, `export … from`, `import()` and `require()` inside script regions | yes | no | Later candidate: dependencies between component files are outside the initial component support. |

**Parameters.** Each analyzer takes the shared parameters. `paths` is the
*scope*: the files whose relationships are read. Only files in scope can be
the source of an edge, so a dependent outside the scope is not found; the
default scope is the workspace root. `graph` and `analyze_impact` also take:

| MCP parameter | Option | Default | Meaning |
|---|---|---|---|
| `focus` | `--focus <PATH>`, repeatable, one path per flag | none | The files whose connections (`graph`) or dependents (`analyze_impact`, which needs at least one) are reported. A directory means every file below it. Each path must exist, be inside the workspace root and be at or below a `PATH` argument. |
| `direction` | `--direction <in\|out\|both>` | `both` | `graph` with a focus only. `out`: what the focus files depend on. `in`: what depends on them. `both`: the union. |
| `max_depth` | `--max-depth <N>` | `graph`: 1; `analyze_impact`: 1000 | How many edges from a focus file the traversal follows, 1 to 1000. For `graph`, with a focus only. |

The focus files are the files that discovery reaches at or below a `focus`
path, analyzed or not: discovery's directory pruning applies (`.git`, ignored,
vendored and generated directories are not walked), and a file that a later
step leaves out (unrecognized, tests, generated, globs, unsupported language,
skipped) is still a focus file. A focus path that names a file, or a directory
inside a pruned directory, is walked as named: `--focus vendor/lib/x.js` gives
that one file. A focus file need not be analyzed: as the target of an `in`
traversal it only needs analyzed sources (an `import './style.css'` makes
`src/view.tsx` a dependent of the CSS file); only the `out` direction reads a
focus file's own relationships. `graph` explores, and its first useful answer
is the direct neighbourhood, so its default depth is 1. `analyze_impact` asks
for direct and transitive dependents, so its default follows chains to the
end; reaching 1000 is disclosed in `limits_hit`. The traversal costs time in
proportion to the edges it visits, whatever the depth.

**Relationships.** A *relationship* is one occurrence of an import construct in
an analyzed file, with a `kind`, a `specifier` (the target text as written,
without quotes) and a `range`. One statement can hold several relationships
(`import a, b` in Python, `use a::{b, c}` in Rust, a Go `import (…)` block);
they share the statement's range. Relationships inside removed test regions
are not extracted. A file with a parse error gives the relationships of its
recovered tree.

A specifier, `#[path]` value or `include` argument read from a string literal
is resolved by its value, decoded by the language's escape rules: JS/TS strings
and template strings without a substitution (`\xHH`, `\uHHHH` and surrogate
pairs, `\u{…}`, `\0`, single-character escapes, line continuations); Go
interpreted strings (`\xHH`, octal `\OOO`, `\uHHHH`, `\UHHHHHHHH`,
single-character escapes); Rust strings (`\xHH` up to `\x7F`, `\u{…}`,
single-character escapes, line continuations). Go and Rust raw strings are
their own value. The `specifier`, and the `target` of an `unresolved` entry,
keep the written text. A literal that does not decode is `unresolved`, reason
`invalid string literal`.

| Family | Construct | `kind` | `specifier` | `range` |
|---|---|---|---|---|
| JS/TS | `import … from '…'`, `import '…'` | `import`; `type_import` for `import type` | the source string | the statement |
| JS/TS | `export … from '…'`, `export * from '…'` | `reexport` | the source string | the statement |
| JS/TS | `import(…)` | `dynamic_import` | the first argument when it is a string or a template string without a substitution; otherwise the argument's text, `unresolved` with reason `specifier is not a string literal` | the call |
| JS/TS | `require(…)`; TS `import x = require('…')` | `require` | as `dynamic_import` | the call; the statement for `import x = require` |
| Python | `import a.b.c`, `import a as b` | `import` | the dotted name | the statement |
| Python | `from X import n`, `from X import *` | `from_import`, one per imported name, or one for `*` | the module name and the imported name joined by `.`, unless the module name ends with `.` (`from .models import User` gives `.models.User`, `from . import helpers` gives `.helpers`, `from a import *` gives `a.*`) | the statement |
| Go | each import spec | `import` | the import path | the spec |
| Rust | `mod x;` (without a body) | `module` | the name; a preceding `#[path = "…"]` replaces the file probe | the `mod` item, without its attributes |
| Rust | `use` declaration, one per leaf path (`use a::{b, c::d}` gives `a::b` and `a::c::d`; `self` in a list gives the list's prefix; `use a::*` gives `a`; `use a::b as c` gives `a::b`) | `use` | the leaf path | the declaration |
| Rust | `extern crate x;` | `extern_crate` | the name | the declaration |
| Rust | `include!`, `include_str!`, `include_bytes!` | `include` | the string literal, or the argument's text when it is not a string literal (`unresolved`) | the invocation |
| Rust | `mod x;` and `use …;` token sequences inside a macro invocation in item position: at module level or as a statement of a block (wrapper macros such as `cfg_rt! { pub mod a; }`) | `module`, `use` | as above; a `#[path = "…"]` among the attributes directly before the `mod` replaces the file probe; comments between these tokens, and inside the `#[path …]` tokens, are skipped | from the first token (`pub`, `mod` or `use`) to the `;` |

The kinds are `dynamic_import`, `extern_crate`, `from_import`, `import`,
`include`, `module`, `reexport`, `require`, `type_import` and `use`. A Python `from __future__ import …` is not a relationship.

**Outcomes.** Each relationship has exactly one outcome:

| Outcome | Meaning | Where it appears | Effect on `complete` |
|---|---|---|---|
| `resolved` | The family rule finds one or more existing files inside the workspace. | an edge per target file | none |
| `external` | The family rule places the target outside the workspace by a stated test (below). | `details.relationships.external`, and `external` per `analyze_coupling` item | none: the target is not a workspace file |
| `unresolved` | The family rule cannot decide, or decides that the target should be a workspace file and finds none. | `incomplete.unresolved`, with `file`, `range`, `kind`, `target` (the specifier) and `reason` | `false` when the entry is relevant to the question (below) |

An import is never `external` by default. It is `external` only by these
tests: JS/TS, a Node built-in module name, a package that a `package.json` in
the importing file's directory or an ancestor declares in a dependency table
with a registry version, or a `node_modules/<package>/` directory there;
Python, a top-level name that exists under none of the roots and is a
standard-library module or a declared dependency; Go, a standard-library path
(no `.` in the first path element), a path under no workspace module from a
file that belongs to a workspace module, or a path under a module path that a
`replace` of the file's `go.mod` replaces with a target outside the workspace; Rust, a built-in crate name (`std`,
`core`, `alloc`, `proc_macro`, `test`) or a dependency key of the crate's
`Cargo.toml`; every family, a path that leaves the workspace root. Two
overrides apply: a name that the test would call `external` but that names a
project of the workspace outside the vendored directories is `unresolved`,
because a workspace file could be its target; and when a resolution input of
the family could not be read, every relationship of that family that would be
`external` is `unresolved`, reason `<file> could not be read`. Vendored
directories are outside the analyzed project: a package name that resolves
only into one is `external`.

**Resolution.** Every probe lists the parent directory and compares names byte
for byte, so the result is the same on case-sensitive and case-insensitive file
systems. A probe resolves a symlink: a target inside the workspace is used at
its own path, a target outside makes the relationship `external`, and a broken
symlink is no match. A relative path is normalized (`.` and `..` removed)
against the importing file's directory; one that leaves the workspace root is
`external` without a probe. A probe can match a file that discovery excluded or
that is outside `paths`: the relationship is `resolved` and the edge has
`"to_analyzed": false`.

- **JS/TS.** A specifier that starts with `./` or `../` is probed, first match
  wins: for `.js`, `.jsx`, `.mjs` or `.cjs`, the TypeScript source first
  (`.ts`, `.tsx`, `.d.ts` for `.js`; `.tsx` for `.jsx`; `.mts`, `.d.mts` for
  `.mjs`; `.cts`, `.d.cts` for `.cjs`); the path as a file (any extension,
  `./style.css` too); the path plus `.ts`, `.tsx`, `.d.ts`, `.js`, `.jsx`,
  `.mjs`, `.cjs`, `.mts`, `.cts`, `.json`; the path as a directory, by its
  `package.json` `main` (as a file, as a file plus each of those extensions,
  then its own `index` plus each of those extensions; a trailing `/` on
  `main` changes nothing), then `index` plus each of those extensions. No match
  is `unresolved`, reason `no file matches <S>`. A specifier that starts with
  `/` is `unresolved` (`root-relative specifier is not applied`); `node:` is
  `external`; `#` is `unresolved` (`package.json "imports" is not applied`).
  A bare specifier uses the nearest `tsconfig.json` or `jsconfig.json`
  (`tsconfig.json` when both exist): first `compilerOptions.paths` (the
  matching pattern with the longest prefix before `*`; each replacement is
  probed from `baseUrl`, or from the declaring config's directory), then
  `compilerOptions.baseUrl`, then a workspace package whose `package.json`
  `name` is the package name (a package with an `exports` field is
  `unresolved`, `package.json "exports" of <name> is not applied`; a name that
  two `package.json` files declare is `unresolved`), then a dependency whose
  value is `file:`, `link:`, `portal:` or `workspace:` and names a workspace
  location, then the `external` test. Otherwise it is `unresolved`, reason
  `bare specifier is not a declared dependency: <package name>`. A relative
  `extends` of a config is read, and its `paths` and `baseUrl` apply unless the
  extending config sets them.
- **Python.** A file's *own root* is the parent of the topmost directory of the
  chain of directories with `__init__.py` above it, or its own directory when
  that has no `__init__.py`. The *roots*, in order, are the own root, the
  workspace root, and `src/` when it is a directory. A module name is
  resolved as its identifiers joined by `.`, without the whitespace and line
  continuations between them (`import pkg . sub` resolves `pkg.sub`); the
  `specifier` keeps the written text. Identifiers are compared, and module
  files probed, after NFKC normalization, as Python reads them (PEP 3131):
  the names a module binds and unbinds, the segments of a module name and
  the `n` of `from X import n`. `K = 1` written with the Kelvin sign
  (U+212A) binds `K`, so `from pkg import K` targets that `pkg/__init__.py`,
  not `pkg/K.py`; `import ｐkg` (fullwidth `ｐ`) probes `pkg`. `a.b.c` exists under a
  root as `a/b/c/__init__.py`, else `a/b/c.py`; a directory without
  `__init__.py` is a namespace package (it exists, with no file). The name is
  found segment by segment, as Python imports it: each segment before the last
  must be a package (a regular package or a namespace package) in the one
  before it, the package checked before a module file. A module file there
  stops the search: with `a.py` and `a/b.py` but no `a/__init__.py`,
  `import a.b` is `unresolved` (`a is not a package`). The submodules
  of a regular package are found in its directory as written, also when its
  `__init__.py` is a symlink to a file elsewhere; that file is read and
  reported at its own path. `import
  a.b.c` uses the first root under which `a` is a module or regular package,
  else the first under which it is a namespace package. `from X import n`
  targets `X`'s file when its top-level statements leave `n` bound (a
  `match` binds the capture names of its `case` patterns,
  such as `case n:` or `case [_, n]:`, and the names its case bodies bind;
  an annotation binds only with a value: `n: int = 1` binds, `n: int` does
  not; `n += 1` and `type n = …` bind; `n := …` binds wherever the module
  runs it, also in a condition, a call argument, a list, set or dict
  comprehension, a default value, a decorator or a base class, but not in a
  `def`, `lambda` or `class` body or a generator expression (its body runs
  only when it is iterated); `except … as n` does not bind, as `n` is deleted at the end
  of the handler; a module-level `del n` unbinds, a `del` inside a block
  does not; a `del` runs its targets from left to right, and a `:=` in a
  target binds: `del items[(n := 0)]` binds `n`, `del items[(n := 0)], n`
  does not; `global n` does not bind), else the submodule `X.n`, and also
  `X`'s file when it has a `from … import *`. A
  relative import (`.`, `..models`) resolves in the package of the file, and
  is `unresolved` outside a package (`relative import outside a package`) or
  above the top-level package (`relative import beyond the top-level
  package`). A top-level name found under no root is `unresolved` when a
  module or regular package of that name exists elsewhere in the workspace
  (`<a> is a module of the workspace outside the roots: <path>`), `external`
  when it passes the external test (a standard-library module of the list
  below, or a distribution name, normalized by PEP 503, declared in a
  `pyproject.toml`, `requirements*.txt` or `setup.cfg` in the file's directory
  or an ancestor), else `unresolved`.
- **Go.** The module map is the set of `go.mod` files in the workspace (not in
  directories named `testdata` or starting with `_` or `.`). A `go.mod` is
  read as the go command reads it: a quoted string (interpreted `"…"`,
  decoded by Go's escapes, or raw `` `…` ``) is one word, and `//` starts a
  comment only outside a string, in a single-line directive and in a
  `replace ( … )` block; `replace example.com/lib => "./local lib"` replaces
  with the directory `./local lib`. A `go.mod` that the go command rejects
  is an input error (its `resolution_inputs` entry gets `error`, and the
  result is incomplete): a string not closed on its line or that does not
  decode, a `( … )` block not closed, a `module` directive without exactly
  one path or a second `module` directive, a `replace` directive that is not
  `old [version] => new [version]`, or no `module` directive. Every import of
  a file whose own `go.mod` is such a file, except `C`, is `unresolved`
  (`<go.mod> could not be read`). When the first well-formed `module` line of
  such a `go.mod` can be read, its module path stays in the module map with
  its directory, and an import under that path is `unresolved`
  (`<go.mod> could not be read`) even when another module of the same path
  would resolve it. An import path
  under a module path (or under a `replace` directive with a relative path
  inside the workspace) names the package directory below that module's
  directory. A `replace` in the importing file's `go.mod`, with or without a
  version, replaces its module path whatever its target: other workspace
  modules that declare the same path are never candidates. A relative path
  (`.`, `..`, or one starting with `./` or `../`) inside the workspace makes its directory the only directory of that module
  path; a relative path outside the workspace, or a module path with a
  version, makes an import under the replaced path `external`. A replacement
  directory is compared with the module that owns a package at its own path,
  symlinks inside the workspace resolved, as package files are: `./alias`, a
  symlink to `actual`, gives the files of `actual`; a directory whose symlink
  leads outside the workspace is outside it. When exactly one such directory exists, belongs to that module and
  holds a `.go` file that is not a `*_test.go` file, the import has one edge to
  each such file in it. Two are `unresolved` (`ambiguous import: <module
  paths>`); none is `unresolved` (`no Go package files for <I> in the
  workspace`). `C` (cgo) is `external`. A file under no `go.mod` of the
  workspace gives `unresolved` (`file is under no go.mod in the workspace`) for
  a path that is not standard library. Test files are never edge targets.
- **Rust.** The crates are the `[package]` entries of the workspace's
  `Cargo.toml` files, with their roots (`[lib]`, else `src/lib.rs`; `[[bin]]`
  paths, else `src/main.rs`, `src/bin/*.rs`, `src/bin/*/main.rs`; `build.rs`;
  `examples/*.rs`, `benches/*.rs`, `tests/*.rs`) and their dependencies. The
  module tree follows the Rust Reference: `mod x;` probes `<dir>/x.rs`, then
  `<dir>/x/mod.rs`, where `<dir>` is the module file's directory when the file
  is a crate root, a `mod.rs` or a `#[path]` file, else that directory plus the
  file's stem; `#[path = "p"]` replaces the probe (comments inside the
  attribute are skipped). An absolute `#[path]` is `unresolved` (`absolute
  path is not resolved: <path>`); one that leaves the workspace is
  `external`. The same holds for each `mod x;` inside an inline module with
  such a `#[path]` (`#[path = "/outside"] mod inline { mod x; }`), at any
  depth: the inline module has no directory, and none is probed. A raw identifier `r#name` is the identifier
  `name`: `mod r#type;` probes `type.rs`, then `type/mod.rs`, and `use`
  segments, `extern crate` names, declared names and attribute names
  compare without `r#`; the relationship's target keeps the written
  spelling. A `use` path starts at the
  crate root (`crate`), the current module (`self`), its parent (`super`), a
  child module, the package's own lib (from a bin, example, bench, test or
  `build.rs`), a path dependency or a workspace crate that the crate depends
  on; it follows module segments, and its first remaining segment must be an
  item that the reached module's file declares (or the file has a glob `use`).
  A dependency is named as Cargo names it: by its key when the entry renames
  the package (`baz = { package = "foo", … }`, also through an inherited
  `workspace = true` entry), else by the depended-on crate's lib name
  (`[lib] name`, else its package name with `-` replaced by `_`); a
  dependency outside the workspace is named by its key.
  A `use` inside a function, closure or other block body resolves as rustc
  does: an inline module or an item declared in that body, or in a block
  around it, is found first (`fn f() { mod x { … } use x::Y; }`). A `use`
  in such a body binds its leaves and aliases there, in the whole block and
  the blocks inside it, also before the `use`: a path whose first segment is
  such a binding resolves through the binding's path, from the binding's
  `use` (`fn f() { use crate::b as a; use a::Thing; }` targets the file of
  `b`). A name that the body's scopes do not declare is also resolved
  through each glob `use` of those scopes (`use m::*;`), and the targets
  are combined with those of the rest of the lookup. Such an
  inline module is not part of the crate's module tree. Inside it, `self` is
  that module and `super` is the module around it, which ends at the module
  that holds the body; directly in a body, `self` is the module that holds
  the body. An inline module in a body does not see the body around it:
  only its own names, the crates, and `crate`, `self` and `super` paths
  apply. A path that stays inside the body targets the file itself, which is
  a self-relationship: it is `resolved` and gives no edge.
  A `mod x;` inside a body belongs to that body's scope, as an inline module
  there does. rustc loads its file only through `#[path]`, so without one the
  declaration is `unresolved` (`a file module inside a block needs a #[path]
  attribute`). The `#[path]` is relative to the directory that a `#[path]`
  outside the body would use, plus one directory for each inline module of
  the body around the declaration (its own `#[path]`, else its name). The
  declaration is a `module` relationship to the file, and the file is in the
  crate tree, but `x` is not a child of the module around the body:
  `crate::x` from elsewhere does not reach it, and a path inside the body
  finds it first (`fn f() { #[path = "b.rs"] mod a; use a::Thing; }`
  targets `b.rs`). In that file, `super` is the inline module of the body
  around the declaration, else the module that holds the body; it does not
  see the body's own items. The `mod`, `use` and item forms of a macro
  invocation in a body belong to the body's scope in the same way
  (`fn f() { cfg_x! { #[path = "b.rs"] mod a; } }`), never to the module
  around it.
  A file is in a crate tree when that tree's modules reach it, through any
  `#[path]`, not by its directory: an example, bench or test root that loads
  `src/shared.rs` has it in its tree. The trees of every workspace crate
  count, not only those of the package of the file's nearest `Cargo.toml`,
  and each tree resolves the file with its own package (lib name,
  dependencies, `crate`). A file in several crate trees, or loaded as several
  modules of one tree, resolves each relationship in every tree and every
  module that loads it, in root order (the trees of the file's own package
  first, then those of the other crates by directory): it is `resolved` when
  any of them resolves it, with one edge to each distinct target, and
  `unresolved` only when none resolves it, with the reason of the first tree.
  `include!` paths are relative to the declaring file. A `Cargo.toml` that
  cannot be read makes every relationship of its package `unresolved`.

**What the dependency analyzers read.** Besides the files in scope, they read:

- *Resolution inputs*: the configuration files found in the workspace,
  whatever `paths` says, outside pruned directories, and only when an analyzed
  file of their family needs them. Each is listed in
  `details.resolution_inputs` (`{ "file", "kind" }`, at most 100, with
  `resolution_inputs_total`); one that cannot be read or parsed keeps its entry
  with an `error` key, and the relationships whose rule reads it are
  `unresolved`, reason `<file> could not be read`. Such an input counts in
  `incomplete.counts.failed_inputs` and makes the result incomplete by itself
  (`complete` is `false`), also when every relationship resolves: a malformed `package.json` or `Cargo.toml` could
  have declared a name that competes with another package or crate. A
  resolution input that is
  a symlink to a regular file inside the workspace is read through its target
  and listed at the symlink's own path; its package or module directory is the
  symlink's directory. A symlink whose target leaves the workspace, is not a
  regular file, or does not exist is an input that cannot be read.

  | File | `kind` | Family | What is read |
  |---|---|---|---|
  | `package.json` | `package.json` | JS/TS | `name`, `main`, the presence of `exports`, the keys of `dependencies`, `devDependencies`, `peerDependencies`, `optionalDependencies` |
  | `tsconfig.json`, `jsconfig.json`, and each file a relative `extends` names (comments and trailing commas accepted) | `tsconfig` | JS/TS | `compilerOptions.baseUrl`, `compilerOptions.paths`, `extends` |
  | `go.mod` | `go.mod` | Go | `module`, `replace` lines |
  | `Cargo.toml` | `Cargo.toml` | Rust | `[package] name`, `[lib] name` and `path`, `[[bin]] path`, the dependency table keys |
  | `pyproject.toml`, `requirements*.txt`, `setup.cfg` | `pyproject.toml`, `requirements`, `setup.cfg` | Python | the declared distribution names |

  A `package.json`, `go.mod` or `Cargo.toml` below a test directory (`test`,
  `tests`, `__tests__`, `spec`, `testdata`) adds no workspace package, module
  or crate, so a test fixture that copies a real package does not create a
  duplicate.
- *Support reads*: source files that are not analyzed but that resolution
  needs: the Rust module files of every crate tree of an analyzed file's
  package (each tree is read once, to find every module that loads the file)
  and those on a `use` path into another crate, and a module file whose names a `from X import n` or a `use` checks,
  when that file is outside `paths` or excluded by discovery. Each is read and
  parsed only for that purpose, with the grammar of the family that needs it
  whatever the file's extension (a Python module file as Python, a Rust module
  file as Rust, so a `#[path]` module without `.rs` and an `__init__.py` that
  links to `init.js` are read), and an analyzed file read this way keeps its
  own language in its analysis. The reads are under the 8 MiB, regular-file
  and UTF-8 bounds, inside the workspace and outside pruned directories. Such
  a file counts nowhere in `coverage`, and its own relationships are not
  edges. When it cannot be read, the relationship that needed it is
  `unresolved`, reason `<file> could not be read`.
- *Probe listings*: the directory listings of the probes, including the
  existence check of `node_modules/<package>/` in directories that discovery
  prunes (metadata only; nothing in them is read).
- *Removed Rust test regions*: the text of a removed test region is read only
  for its `mod` declarations and inline modules, at any depth, with their
  `#[path]` attributes and the `mod` forms of item-position macros, which
  build the module tree (so a `src/tests.rs` that `#[cfg(test)] mod tests;`
  loads is reached, and so is a `src/checks/helper.rs` that
  `#[cfg(test)] mod checks { mod helper; }` loads). It is never analyzed, and
  none of its relationships is reported.

Nothing else is read, and nothing is written.

**Edges.** An *edge* is an ordered pair (source file, target file) with at
least one resolved relationship from the source to the target. The source is
an analyzed file and the target is a workspace file. All relationships from
one source to one target form one edge. A relationship whose target is its own
source gives no edge and counts as `resolved`. `to_analyzed` is `true` when the
target is an analyzed file of the same scope, else `false` (a CSS file, an
excluded test file, a file outside `paths`); a traversal does not continue from
a target with `to_analyzed: false`, because its relationships are unknown.

```json
{"file":"src/main.ts","to":"src/a.ts","to_analyzed":true,
 "kinds":["import"],
 "evidence":[{"range":"1:1-1:25","kind":"import","specifier":"./a"}],
 "evidence_total":1}
```

`kinds` is the set of kinds in the edge; `evidence` holds at most 5
relationships, in location order, with `evidence_total`. A *step*, used in
cycle paths and impact chains, is the compact form
`{ "file", "range", "kind", "specifier", "to" }` of an edge's first
relationship.

**Common `details`.** Every dependency analyzer returns
`relationships` (`total`, `resolved`, `external`, `unresolved`, counted over
every relationship of every analyzed file, also for `graph` and
`analyze_impact`), `kinds` with `kinds_total` (the kinds that occur, in byte
order), and `resolution_inputs` with `resolution_inputs_total`.

**Which unresolved relationships count.** An unresolved relationship is listed
in `incomplete.unresolved`, and makes `complete` `false`, when it is relevant
to the question:

| Analyzer | Relevant unresolved relationships |
|---|---|
| `analyze_coupling`, `graph` without `focus` | every one |
| `analyze_cycles` | every one, except kind `module` (a `module` edge cannot be part of a cycle) |
| `graph` with `direction: out` | those of the visited files whose outgoing relationships the traversal reads |
| `graph` with `direction: in`, `analyze_impact` | those of every analyzed file in a family of a focus file, plus every unresolved JS/TS relationship and every unresolved Rust `include` (either can name a file of any language) |
| `graph` with `direction: both` | the union of the two rows above |

An irrelevant one is not listed, but still counts in
`details.relationships.unresolved`. So an unresolved import never implies that
a file has no dependents: an `analyze_impact` result with a relevant
unresolved relationship is never `no_findings`.

**Not modeled.** These relationships are not seen or not followed:

1. Python `sys.path` entries other than the roots (`PYTHONPATH`, `.pth`
   files, test-runner `pythonpath` settings): a module found only through them
   is `external` or `unresolved`.
2. Implicit relationships without an import construct: Go files of one
   package use each other without an import; Python parent-package
   `__init__.py` files that an import also runs; Rust paths in expressions
   without `use`; JavaScript globals.
3. Bundler constructs such as Vite's `import.meta.glob`, and relative imports
   inside a namespace-only Python tree (no `__init__.py`), which are
   `unresolved` (`relative import outside a package`) although Python accepts
   them when the module runs as part of the package.
4. Dynamic imports with a computed specifier (`import(name)`, `require(x)`):
   extracted and `unresolved`, never dropped.
5. Other constructs: Python `importlib` and `__import__`, JS
   `new URL(…, import.meta.url)`, triple-slash references, Rust `macro_rules!`
   imports.
6. Build configuration: Go build constraints, Rust `cfg`,
   `cfg_attr(…, path)` and features, bundler aliases (webpack, Vite) and
   root-relative `/…` specifiers, `package.json` `exports` and `imports` maps,
   non-relative `tsconfig` `extends` and project `references`, `go.work` (each
   workspace module is found through its own `go.mod`).
7. Names the rules cannot map: a Python import name that differs from its
   distribution name (`yaml` for `PyYAML`) is `unresolved`; Rust macro output
   other than the passed-through `mod`, `use` and item forms is not seen, so a
   `use` into it is `unresolved`; Rust 2015-edition paths; a package name that
   resolves only into a vendored directory is `external`, so the dependents of
   a vendored file are found only through relative paths.
8. Symbol-level relationships: an edge says that a file imports another file,
   not which symbols it uses or whether it uses them.

**`graph`.** The findings are edge objects with one more field, `depth`.
Without `focus`, every edge whose source is an analyzed file, with `depth`
`null`; `direction` and `max_depth` are errors there. With `focus`, a
breadth-first traversal from the focus files (distance 0) visits files in
distance order, then path order: `out` follows edges from a visited file to
its targets, `in` from their sources to a visited file. An edge is reported
when its near end (the source for `out`, the target for `in`) has a distance
*d* below `max_depth`; its `depth` is *d* + 1. `both` reports the union, an
edge found by both with the smaller `depth`. When an edge that the traversal
would follow from a file at distance `max_depth` is not in the result,
`limits_hit` has `{"limit":"max_depth","value":<max_depth>,"detail":"<n> files
at depth <max_depth> have relationships that were not followed"}` and
`complete` is `false`. Order: `depth`, then `file`, then `to`. `details` adds
`direction` and `max_depth` (the effective values, `null` without focus),
`focus` (the focus paths, at most 30) with `focus_total`, `focus_files` (the
number of focus files), `focus_not_analyzed` (focus paths under which no file
was analyzed, at most 30), `focus_files_not_analyzed` (each focus file that is
not analyzed, `{ "file", "reason" }`, at most 30), each with its `_total`,
`files` (the distinct files in all reported edges, before the `limit` cut) and
`not_followed` (the targets with `to_analyzed: false` that the traversal
reached, `{ "file" }`, at most 100, with `not_followed_total`). A reason is one
of `excluded as tests`, `excluded as generated`, `excluded as vendored`,
`excluded as ignored`, `left out by include or exclude`, `unrecognized`,
`language not supported: <language>` and `skipped: <kind>`.

**`analyze_cycles`.** The cycle graph is the set of edges among analyzed files
with `to_analyzed: true`, without the edges whose only kind is `module`: a
Rust `mod x;` states that a file contains a child module, and nearly every
child refers back to its parent, so counting containment would make almost
every crate one cycle. An edge with `module` and another kind counts. Each
strongly connected component of two or more files is one finding: `file` (the
member first in path order), `members` (in path order, at most 20, with
`members_total`), `edges_total` (the edges between members), and `path`, one
shortest cycle through `file`, as steps, starting and ending at `file` (a
breadth-first search from `file` over edges inside the component, visiting
targets in path order, stopping at the first edge back to `file`; at most 20
steps, with `path_total`). Order: `members_total`, highest first, then `file`.
`details` adds `cyclic_files` (the files in all components, before the `limit`
cut) and `not_followed` with `not_followed_total` (the targets with
`to_analyzed: false`, which the cycle graph leaves out). `no_findings` means
no cycle among the analyzed files, on complete evidence. Every unresolved
relationship except kind `module` makes `complete` `false`, because it could
close a cycle.

**`analyze_coupling`.** Over the edges (one per source and target, so repeated
imports and several kinds count once; a self-relationship counts zero):

| Value | Formula |
|---|---|
| `fan_in` | the number of distinct analyzed files with an edge to the file |
| `fan_out` | the number of distinct workspace files the file has an edge to |
| `degree` | `fan_in + fan_out` |
| `instability` | `fan_out / (fan_in + fan_out)`, rounded to 3 decimals: 0 = only depended on, 1 = only depending |
| `external`, `unresolved` | the file's relationships with that outcome; in no formula, they show how far `fan_out` is a lower bound |

One finding per analyzed file with `degree` 1 or more:
`{ "file", "fan_in", "fan_out", "degree", "instability", "external",
"unresolved" }`. Order: `degree`, highest first, then `fan_in`, highest first,
then `file`. `details` adds `formulas` (the four formulas, as text) and
`edges` (the edges among the analyzed sources). `fan_in` counts only analyzed
files: a scope narrower than the workspace undercounts it.

**`analyze_impact`.** A dependent is a file that imports a focus file, directly or through other files. It is exposed to a change in the focus file. This is not proof that it will break, and a file that is not listed is not proof that it is safe: relationships that act-lite does not model (see the README) are not followed.

`focus` is required. The traversal is `graph`'s `in` traversal from the focus
files, with `max_depth` 1000 by default; each analyzed file reached that is not
itself a focus file is one finding: `file`, `depth` (the distance to the
nearest focus file: 1 is a direct dependent, more is transitive), `chain` (the
steps from the dependent to a focus file, fixed by the traversal: each file
keeps the edge through which it was first reached; at most 20 steps, with
`chain_total`, equal to `depth`), and `reaches` (the focus file at the end of
`chain`). Order: `depth`, then `file`. When a file at distance `max_depth` has
a dependent that is neither a focus file nor reached, `limits_hit` has
`{"limit":"max_depth","value":<max_depth>,"detail":"<n> files at depth
<max_depth> have dependents that were not followed"}` and `complete` is
`false`. `details` adds `max_depth`, the `focus` keys of `graph`, and `direct`
and `transitive` (dependents at depth 1 and at depth 2 or more, before the
`limit` cut). A focus file that depends on another focus file is not a
dependent. `no_findings` means no dependent, on complete evidence.

**Request errors.** In addition to the shared ones, checked in this order
after `--limit`:

| Request error | Message |
|---|---|
| `--max-depth` outside 1 to 1000 | `max_depth must be between 1 and 1000, got <n>` |
| `direction` not `in`, `out` or `both` (over MCP; the command line rejects it with exit 2 and lists the values) | `direction must be one of in, out, both, got <value>` |
| `analyze impact` without `--focus` | `impact needs at least one focus path` |
| `analyze graph` with `--max-depth` and no `--focus` | `max_depth needs a focus path` |
| `analyze graph` with `--direction` and no `--focus` | `direction needs a focus path` |
| A `--focus` path does not exist | the not-found text |
| A `--focus` path is outside the workspace root | `path must be inside the workspace root: <path>` |
| A `--focus` path is not at or below a `PATH` argument | `focus path is not inside the requested paths: <path>` |
| `analyze graph --direction out` and no focus file is analyzed (checked after discovery, after the empty-scope check) | `no focus file can be analyzed: <file> (<reason>)[, …]`, at most 10 entries, then `, …`; a focus directory with no file in scope is written `<dir>/ (no file)` |

A `--max-depth` that is not an integer from 0 to 4294967295 is rejected with
exit 2.

**Bounds.** These analyzers read every in-scope file of up to 8 MiB and have no
hard time or memory cap; cancel a run to bound its time. The analysis bounds
are `max_depth` and the Rust module tree: one module tree holds at most 10,000
module instances (a file that several `mod` declarations load is one instance
for each). Past that, the tree's other modules are not expanded, the files only
they load are not reached, and `limits_hit` has
`{"limit":"rust_module_instances","value":10000,"detail":"the module tree of
<root> reached 10000 module instances; its other modules were not expanded"}`,
so `complete` is `false`. One relationship makes at most 10,000 lookups through
the `use` bindings and globs of a body (each binding or glob with each path it
is applied to is one lookup). Past that, the relationship keeps the targets
found so far, and `limits_hit` has
`{"limit":"rust_use_lookups","value":10000,"detail":"the use <path> in <file>
reached 10000 lookups through block-local bindings and globs; its other lookups
were not followed"}`, so `complete` is `false`. These two are the only
`limits_hit` entries of `analyze_cycles` and `analyze_coupling`. Nested lists are cut at: `evidence` 5,
`members`, `path` and `chain` 20, `focus`, `focus_not_analyzed` and
`focus_files_not_analyzed` 30, `resolution_inputs` and `not_followed` 100. They
start and use no language server: `evidence` is
`{"sources":["tree-sitter"],"language_servers":[]}` when a file is analyzed.

**Examples.** The workspace `acyclic` holds an empty `.git/` directory and four
files:

```text
src/a.ts   import { b } from './b';
           import fs from 'node:fs';
src/b.ts   import { c } from './c';
src/c.ts   export const c = 1;
src/d.ts   import './b';
           import './c';
```

The edges are `src/a.ts` → `src/b.ts`, `src/b.ts` → `src/c.ts`,
`src/d.ts` → `src/b.ts` and `src/d.ts` → `src/c.ts`, with one `external`
(`node:fs`). In every example below, `complete` is `true`, `total` is the
number of findings, `truncated` is `false`, `coverage` is 4 analyzed
TypeScript files, every `excluded` and `incomplete` list is empty, and
`details.relationships` is
`{"total":5,"resolved":4,"external":1,"unresolved":0}` with
`"kinds":["import"]` and no resolution input.

`act-lite --workspace acyclic analyze graph --focus src/b.ts --direction in`
(MCP: `graph` with `{"focus":["src/b.ts"],"direction":"in"}`) gives `status`
`findings` and:

```json
"findings":[{"file":"src/a.ts","to":"src/b.ts","to_analyzed":true,"depth":1,"kinds":["import"],"evidence":[{"range":"1:1-1:25","kind":"import","specifier":"./b"}],"evidence_total":1},
            {"file":"src/d.ts","to":"src/b.ts","to_analyzed":true,"depth":1,"kinds":["import"],"evidence":[{"range":"1:1-1:14","kind":"import","specifier":"./b"}],"evidence_total":1}]
```

with `details` `"direction":"in"`, `"max_depth":1`, `"files":3`,
`"focus":["src/b.ts"]` and `"focus_files":1`.

`act-lite --workspace acyclic analyze coupling` (MCP: `analyze_coupling` with
`{}`) gives `status` `findings` and:

```json
"findings":[{"file":"src/b.ts","fan_in":2,"fan_out":1,"degree":3,"instability":0.333,"external":0,"unresolved":0},
            {"file":"src/c.ts","fan_in":2,"fan_out":0,"degree":2,"instability":0,"external":0,"unresolved":0},
            {"file":"src/d.ts","fan_in":0,"fan_out":2,"degree":2,"instability":1,"external":0,"unresolved":0},
            {"file":"src/a.ts","fan_in":0,"fan_out":1,"degree":1,"instability":1,"external":1,"unresolved":0}]
```

with `details` `"edges":4`.

`act-lite --workspace acyclic analyze impact --focus src/c.ts` (MCP:
`analyze_impact` with `{"focus":["src/c.ts"]}`) gives `status` `findings`
and:

```json
"findings":[{"file":"src/b.ts","depth":1,"reaches":"src/c.ts","chain":[{"file":"src/b.ts","range":"1:1-1:25","kind":"import","specifier":"./c","to":"src/c.ts"}],"chain_total":1},
            {"file":"src/d.ts","depth":1,"reaches":"src/c.ts","chain":[{"file":"src/d.ts","range":"2:1-2:14","kind":"import","specifier":"./c","to":"src/c.ts"}],"chain_total":1},
            {"file":"src/a.ts","depth":2,"reaches":"src/c.ts","chain":[{"file":"src/a.ts","range":"1:1-1:25","kind":"import","specifier":"./b","to":"src/b.ts"},{"file":"src/b.ts","range":"1:1-1:25","kind":"import","specifier":"./c","to":"src/c.ts"}],"chain_total":2}]
```

with `details` `"max_depth":1000`, `"direct":2` and `"transitive":1`.

`act-lite --workspace acyclic analyze cycles` (MCP: `analyze_cycles` with
`{}`) gives `status` `no_findings`, `findings` `[]` and `details`
`"cyclic_files":0`. The workspace `cyclic` holds an empty `.git/` directory
and three files:

```text
src/a.ts     import { b } from './b';
             export const a = 1;
src/b.ts     import { a } from './a';
             export const b = a;
src/main.ts  import { a } from './a';
```

`act-lite --workspace cyclic analyze cycles` gives `status` `findings`,
`complete` `true`, `details.relationships`
`{"total":3,"resolved":3,"external":0,"unresolved":0}`, `"cyclic_files":2`,
and:

```json
"findings":[{"file":"src/a.ts","members":[{"file":"src/a.ts"},{"file":"src/b.ts"}],"members_total":2,"edges_total":2,
             "path":[{"file":"src/a.ts","range":"1:1-1:25","kind":"import","specifier":"./b","to":"src/b.ts"},
                     {"file":"src/b.ts","range":"1:1-1:25","kind":"import","specifier":"./a","to":"src/a.ts"}],"path_total":2}]
```

**Fixed name lists.** The Node built-in modules (the `node:module`
`builtinModules` list): `_http_agent`, `_http_client`, `_http_common`, `_http_incoming`, `_http_outgoing`, `_http_server`, `_stream_duplex`, `_stream_passthrough`, `_stream_readable`, `_stream_transform`, `_stream_wrap`, `_stream_writable`, `_tls_common`, `_tls_wrap`, `assert`, `assert/strict`, `async_hooks`, `buffer`, `child_process`, `cluster`, `console`, `constants`, `crypto`, `dgram`, `diagnostics_channel`, `dns`, `dns/promises`, `domain`, `events`, `fs`, `fs/promises`, `http`, `http2`, `https`, `inspector`, `inspector/promises`, `module`, `net`, `os`, `path`, `path/posix`, `path/win32`, `perf_hooks`, `process`, `punycode`, `querystring`, `readline`, `readline/promises`, `repl`, `stream`, `stream/consumers`, `stream/promises`, `stream/web`, `string_decoder`, `sys`, `timers`, `timers/promises`, `tls`, `trace_events`, `tty`, `url`, `util`, `util/types`, `v8`, `vm`, `wasi`, `worker_threads`, `zlib`.

The Python standard-library modules (Python 3.13's `sys.stdlib_module_names`):
`__future__`, `_abc`, `_aix_support`, `_android_support`, `_apple_support`, `_ast`, `_asyncio`, `_bisect`, `_blake2`, `_bz2`, `_codecs`, `_codecs_cn`, `_codecs_hk`, `_codecs_iso2022`, `_codecs_jp`, `_codecs_kr`, `_codecs_tw`, `_collections`, `_collections_abc`, `_colorize`, `_compat_pickle`, `_compression`, `_contextvars`, `_csv`, `_ctypes`, `_curses`, `_curses_panel`, `_datetime`, `_dbm`, `_decimal`, `_elementtree`, `_frozen_importlib`, `_frozen_importlib_external`, `_functools`, `_gdbm`, `_hashlib`, `_heapq`, `_imp`, `_interpchannels`, `_interpqueues`, `_interpreters`, `_io`, `_ios_support`, `_json`, `_locale`, `_lsprof`, `_lzma`, `_markupbase`, `_md5`, `_multibytecodec`, `_multiprocessing`, `_opcode`, `_opcode_metadata`, `_operator`, `_osx_support`, `_overlapped`, `_pickle`, `_posixshmem`, `_posixsubprocess`, `_py_abc`, `_pydatetime`, `_pydecimal`, `_pyio`, `_pylong`, `_pyrepl`, `_queue`, `_random`, `_scproxy`, `_sha1`, `_sha2`, `_sha3`, `_signal`, `_sitebuiltins`, `_socket`, `_sqlite3`, `_sre`, `_ssl`, `_stat`, `_statistics`, `_string`, `_strptime`, `_struct`, `_suggestions`, `_symtable`, `_sysconfig`, `_thread`, `_threading_local`, `_tkinter`, `_tokenize`, `_tracemalloc`, `_typing`, `_uuid`, `_warnings`, `_weakref`, `_weakrefset`, `_winapi`, `_wmi`, `_zoneinfo`, `abc`, `antigravity`, `argparse`, `array`, `ast`, `asyncio`, `atexit`, `base64`, `bdb`, `binascii`, `bisect`, `builtins`, `bz2`, `cProfile`, `calendar`, `cmath`, `cmd`, `code`, `codecs`, `codeop`, `collections`, `colorsys`, `compileall`, `concurrent`, `configparser`, `contextlib`, `contextvars`, `copy`, `copyreg`, `csv`, `ctypes`, `curses`, `dataclasses`, `datetime`, `dbm`, `decimal`, `difflib`, `dis`, `doctest`, `email`, `encodings`, `ensurepip`, `enum`, `errno`, `faulthandler`, `fcntl`, `filecmp`, `fileinput`, `fnmatch`, `fractions`, `ftplib`, `functools`, `gc`, `genericpath`, `getopt`, `getpass`, `gettext`, `glob`, `graphlib`, `grp`, `gzip`, `hashlib`, `heapq`, `hmac`, `html`, `http`, `idlelib`, `imaplib`, `importlib`, `inspect`, `io`, `ipaddress`, `itertools`, `json`, `keyword`, `linecache`, `locale`, `logging`, `lzma`, `mailbox`, `marshal`, `math`, `mimetypes`, `mmap`, `modulefinder`, `msvcrt`, `multiprocessing`, `netrc`, `nt`, `ntpath`, `nturl2path`, `numbers`, `opcode`, `operator`, `optparse`, `os`, `pathlib`, `pdb`, `pickle`, `pickletools`, `pkgutil`, `platform`, `plistlib`, `poplib`, `posix`, `posixpath`, `pprint`, `profile`, `pstats`, `pty`, `pwd`, `py_compile`, `pyclbr`, `pydoc`, `pydoc_data`, `pyexpat`, `queue`, `quopri`, `random`, `re`, `readline`, `reprlib`, `resource`, `rlcompleter`, `runpy`, `sched`, `secrets`, `select`, `selectors`, `shelve`, `shlex`, `shutil`, `signal`, `site`, `smtplib`, `socket`, `socketserver`, `sqlite3`, `sre_compile`, `sre_constants`, `sre_parse`, `ssl`, `stat`, `statistics`, `string`, `stringprep`, `struct`, `subprocess`, `symtable`, `sys`, `sysconfig`, `syslog`, `tabnanny`, `tarfile`, `tempfile`, `termios`, `textwrap`, `this`, `threading`, `time`, `timeit`, `tkinter`, `token`, `tokenize`, `tomllib`, `trace`, `traceback`, `tracemalloc`, `tty`, `turtle`, `turtledemo`, `types`, `typing`, `unicodedata`, `unittest`, `urllib`, `uuid`, `venv`, `warnings`, `wave`, `weakref`, `webbrowser`, `winreg`, `winsound`, `wsgiref`, `xml`, `xmlrpc`, `zipapp`, `zipfile`, `zipimport`, `zlib`, `zoneinfo`.

## Repository discovery

An analyzer walks each requested path below the workspace root: a directory
recursively, a file as itself. With no path, it walks the root. A relative
path resolves against the workspace root. A path that does not exist, or
that is outside the root after symlinks and `..` are resolved, is an error
(`path must be inside the workspace root: <path>`). A file that two paths
reach is analyzed once. No analyzer stops or refuses because the scope holds
many files.

Discovery applies these steps in order. The first step that matches decides
what happens to an entry, and in which `excluded` list it is reported:

| Step | Matches | Result | Bypassed by |
|---|---|---|---|
| 0 | An entry named `.git` | left out, not reported | — |
| 1 | An ignored path | `excluded.ignored` | `--include-ignored` |
| 2 | A vendored directory | `excluded.vendored` | `--include-vendored` |
| 3 | A generated directory | `excluded.generated` | `--include-generated` |
| 4 | Fails `--include` or matches `--exclude` | left out, not reported | — |
| 5 | Not recognized by any grammar | counted in `coverage.unrecognized_files` | — |
| 6 | A test file, by name | `excluded.tests` | `--include-tests` |
| 7 | A generated file, by name | `excluded.generated` | `--include-generated` |
| 8 | A symlink | not followed (below) | — |
| 9 | A generated file, by header | `excluded.generated` | `--include-generated` |
| — | Otherwise | in scope: counted in `coverage.languages`, then read and parsed | — |

Steps 1–3 prune directories before the globs apply, so an excluded directory
is reported even when `--include` matches nothing in it. Steps 2–3 apply to
real directories only. Steps 1 and 4 apply to a symlink by its name; steps
5–7 and 9 do not apply to a symlink. Tests are excluded by default for every
analyzer. Every name and pattern below is case-sensitive unless stated.

**Named paths.** A named path follows the same steps. Steps 0–3 also apply to
each directory between the workspace root and the path: a named
`vendor/dep/lib.rs` is excluded by its `vendor` directory and reported as
`excluded.vendored` `[{"path":"vendor/dep/lib.rs"}]`. A named test file is
excluded unless `--include-tests` is given. When nothing is left to analyze,
the request is the empty-scope error, which names the include options. A
named file that no grammar recognizes is counted in
`coverage.unrecognized_files`, not refused.

**Ignored paths.** A path is ignored when git's `gitignore` pattern rules
match it. The patterns come from the `.gitignore` files in the workspace and
in its ancestors up to the work-tree top, and from `.git/info/exclude` at the
work-tree top. The user's global excludes file is not read, and `git` is not
run. The rules apply only when the workspace root or an ancestor contains a
`.git` entry; the work-tree top is the nearest such directory. A directory
below the root that contains a `.git` entry (a nested repository or a
submodule) is walked; its own patterns apply to its contents, and the outer
patterns do not. The root and its ancestors are never ignored. An ignored
directory is reported once, as `"<dir>/"`. An ignored file is reported only
when a grammar recognizes it.

**Vendored directories.** A directory, at any depth, named `vendor`,
`third_party`, `third-party`, `node_modules`, `bower_components`, `Pods` or
`Carthage`, or a directory that contains a `pyvenv.cfg` file (a Python
virtual environment). It is reported once, as `"<dir>/"`, and is not walked.

**Test files.** A file is a test file when a directory component of its
relative path is `test`, `tests`, `__tests__`, `spec` or `testdata`, or when
its name matches a pattern of its language:

| Language | Test file-name patterns |
|---|---|
| Go | `*_test.go` |
| Python | `test_*.py`, `*_test.py`, `conftest.py` |
| JavaScript, JSX, TypeScript, TSX | `*.test.<ext>`, `*.spec.<ext>` for `js`, `mjs`, `cjs`, `jsx`, `ts`, `tsx` |
| Java, Kotlin, Scala, C#, Swift, PHP | `*Test.<ext>`, `*Tests.<ext>`, `*Spec.<ext>` for `java`, `kt`, `kts`, `scala`, `cs`, `swift`, `php` |
| Dart | `*_test.dart` |
| Ruby | `*_spec.rb`, `*_test.rb`, `test_*.rb` |
| Elixir | `*_test.exs` |
| C, C++ | `*_test.<ext>`, `*_unittest.<ext>`, `test_*.<ext>` for `c`, `cc`, `cpp`, `cxx` |
| Lua | `*_spec.lua`, `*_test.lua` |
| Bash | `*_test.sh`, `test_*.sh` |
| HCL/Terraform | `*.tftest.hcl` |
| Rust, CSS, SCSS, HTML, JSON, YAML, TOML, Markdown, SQL, Dockerfile, JSONC, XML, GraphQL, Protocol Buffers, Make, CMake, Zig, R, Julia, Nix, Vue, Svelte, Astro | the directory rule only |

R `testthat` reads test files only from `tests/testthat/`, which the directory
rule covers; `R/test_x.R` is package source. Julia's `test/runtests.jl` is
covered by the directory rule.

**Generated files and directories.**

- Directory: a directory that contains a `CACHEDIR.TAG` file whose first 43
  bytes are `Signature: 8a477f597d28d172789f06886806bc55` (the Cache Directory
  Tagging Specification; Cargo writes one into `target/`). It is reported
  once, as `"<dir>/"`.
- File name: `*.min.js`, `*.min.css`, `*.pb.go`, `*_pb2.py`,
  `*_pb2_grpc.py`, `*.pb.cc`, `*.pb.h`, `*.g.dart`, `*.freezed.dart`,
  `*.designer.cs` (case-insensitive), `*.g.cs`, `*.generated.*`,
  `package-lock.json`, `pnpm-lock.yaml`.
- Header: a line among the first 20 lines (and the first 4,096 bytes) that
  starts with a comment opener (`//`, `/*`, `*`, `#`, `--`, `<!--` or `;`,
  after leading whitespace) and, on the same line, contains `Code generated`
  followed later by `DO NOT EDIT`, or `@generated`. A string literal
  `"@generated"` does not match. Only regular files in a language the
  analyzer supports are read for the header, also when they are larger than
  the size bound. When the header cannot be read, the file is in
  `skipped_files` with kind `unreadable`.

**Tests embedded in source files.**

| Language | Embedded test code | Treatment without `--include-tests` |
|---|---|---|
| Rust | An item with the attribute `#[cfg(test)]` (usually `mod tests { … }`), and a function with an attribute whose last path segment is `test` (`#[test]`, `#[tokio::test]`) outside such an item | The item's range, from its first attribute to its end, is removed from the analysis input and reported as `excluded.tests` `{ "path", "range" }`. |
| Go | None: Go test code lives only in `*_test.go` files | — |
| Zig | A `test` declaration (`test "name" { … }`, `test name { … }`, `test { … }`) | The declaration's range, from `test` to the closing `}`, is removed from the analysis input and reported as `excluded.tests` `{ "path", "range" }`, as for Rust. |
| Julia | `@test` and `@testset` in source files | Not detected. Not removed. |
| Python | Doctests in docstrings are string content, not code | Not detected. Not removed. |
| Rust, other `cfg` forms | `#![cfg(test)]` as an inner attribute of a file; `#[cfg(all(test, …))]`; `#[cfg(any(test, …))]`; `#[cfg_attr(test, …)]` | A file with `#![cfg(test)]` is a test file (whole file). An item with `cfg(all(test, …))` is a test item, like `cfg(test)`. `cfg(any(test, …))` and `cfg_attr(test, …)` are not test items: the code is also compiled outside tests. |
| Rust, out-of-line | `#[cfg(test)] mod tests;` loads `tests.rs` (or `tests/mod.rs`) beside the module | The declaration's range is removed and reported. The loaded file is excluded only by the directory rule (`tests/mod.rs`); a `src/tests.rs` is analyzed as source. |
| JavaScript/TypeScript | In-source tests (for example `if (import.meta.vitest)`) | Not detected. Not removed. |
| Vue, Svelte, Astro | In-source tests in a script region (for example `if (import.meta.vitest)`) | Not detected. Not removed. |
| All other languages | No embedded-test convention is detected | — |

A parse error inside a removed region is not reported in `parse_failures`.

Files of the added languages are recognized files: they appear in `excluded.*`
and in its counts, and `coverage.unrecognized_files` falls. Findings of the
other languages do not change.

**Symlinks.** Discovery never follows a symlink. A symlink whose target is
inside the workspace is not reported; its target is analyzed at its own path
when it is in scope. A symlink named in a supported language whose target is
outside the workspace is in `skipped_files` with kind
`symlink_outside_workspace`; a broken one has kind `unreadable`. Both count
in `coverage.languages` for the language of the link's own name. A symlink
to a directory outside the workspace is in `skipped_files` as `"<link>/"`
with kind `symlink_outside_workspace`, and makes the result incomplete. Every
other symlink is neither counted nor reported.

**Walk errors and file names.** A directory that cannot be listed is in
`skipped_files` as `"<dir>/"` with kind `walk_error`. A file name that is not
valid UTF-8 gives kind `not_utf8`, with each invalid sequence written as
U+FFFD. A FIFO, socket or device file is not opened by discovery.

## Resource bounds and cancellation

- **Per file:** a file in a language the analyzer supports that is larger
  than 8 MiB (8,388,608 bytes) is not read. It is in `skipped_files` with
  kind `size_limit`, so the result is incomplete, not silently partial. A
  file in a language the analyzer does not support is counted in
  `coverage.languages` and never read, whatever its size.
- **Scope:** there is no file-count limit and no repository-size limit. No
  analyzer stops or refuses because the scope holds many files.
- **Time and memory:** there is no hard time cap and no hard memory cap. An
  analysis reads every in-scope file of up to 8 MiB, one file at a time.
  Cancellation is the way to bound time: on the command line, interrupt the
  process (for example with Ctrl-C), which then prints no result; over MCP,
  cancel the request, and the analysis stops at its next check.
- **Side effects:** an analyzer writes no file, inside or outside the
  workspace, keeps no cache, and starts no language server. The dependency
  analyzers also read configuration files and some files outside the scope
  (see [What the dependency analyzers read](#dependency-analyzers)).

## `act-lite env`

`act-lite env` keeps a project's secrets out of the working tree and out of
an agent's context. Values move to an out-of-repo store; each sequestered line
in `.env` becomes `KEY=#act:sequestered`.

```bash
act-lite env import .env            # sequester every plaintext line of a .env
act-lite env mv NAME                # sequester one existing .env key
act-lite env mv NAME --restore      # write the stored value back into .env
act-lite env add NAME               # add or update one secret (hidden prompt)
printf %s "$VALUE" | act-lite env add NAME --stdin
act-lite env rm NAME                # remove one secret from the store
act-lite env run -- <command>       # run with secrets injected, output redacted
act-lite env list                   # key names, never values
act-lite env get NAME               # redacted
act-lite env get NAME --reveal      # the plaintext value
```

- `import` replaces each plaintext value in `.env` with the marker, keeps
  every other line, and adds a short comment header once. `--force` overwrites a stored value that differs from the
  file's.
- `mv` sequesters one key; `--restore` reverses it. `--force` proceeds
  through a value collision.
- `add` reads the value from a hidden prompt, or from stdin with `--stdin`.
  The value is never an argument, so it does not land in shell history or an
  agent's context. `add` and `rm` change the store only; the repository's
  `.env` is not touched.
- `run` injects the project's secrets into the child process environment.
  The values never enter the command string, and the child's stdout and
  stderr are redacted as they stream. act-lite exits with the child's exit
  code. A value shorter than 6 characters is not redacted; `import`,
  `mv` and `add` warn when that applies.
- `get` prints a redacted line unless `--reveal` is given. `--reveal` is the
  explicit switch that accepts the value entering your terminal or context.

The store is `~/.config/act/secrets/<id>.env` (Windows:
`%APPDATA%\act\secrets\<id>.env`), one file per project, created with mode
0600 in a 0700 directory. On Windows the file and its directory get an ACL
that gives access only to the current user. `<id>` is derived from the project
root: the nearest ancestor directory that contains `.git` (all linked worktrees
of a repository share one store), else the current directory.
`--workspace <dir>` uses `<dir>` as the root exactly as given, with no `.git`
search. `ACT_CONFIG_DIR` replaces `~/.config/act`; else `$XDG_CONFIG_HOME/act`
is used when that variable is set.

act-lite and act101's `act` share the store location, the per-project id and
the marker. A `.env` sequestered by `act env` is read by `act-lite env`, and
the reverse; a user with both binaries sees one set of secrets per project.

`--format` has no effect on `env`; its output is the same under both values.

## Claude Code plugin

The `plugin/` directory is a Claude Code plugin that registers the MCP server
and adds ten skills: nine that you invoke and one shared skill.

- `define-work` turns a request into a design document before code is
  written. It interviews the operator, one question per turn. Each answer is
  a row in the decisions ledger; the operator reviews the remaining choices
  at a gate before anything is built. The design
  is committed and pushed; the pull request opens at delivery.
- `plan-work` plans the work as a resumable work graph.
- `execute-work` runs the work graph to completion.
- `deliver-work` takes finished work to a reviewed, CI-green pull request and
  reports it.
- `take-it-from-here` finishes work that you started. It finds the stage the
  work has reached (a roadmap, a partial design, a half-run work graph, an
  undelivered branch) and runs the remaining stages in one session. The agent
  makes and records each decision; you accept or review the decisions at one
  gate, then approve and merge one final pull request. A roadmap of several
  programs is delivered as stacked pull requests under that final one.
- `diagnose-defect` finds the root cause of a defect and fixes it with a test
  that failed first.
- `review-change` reviews a diff, branch or pull request for code health: the
  structural problems in the changed functions, the duplication that
  touches the change, the files exposed to it (impact) and the dependency
  cycles that involve it, as a report with no edit.
- `audit-debt` audits a repository or directory for technical debt: the files
  where complexity concentrates, the functions over structural thresholds in
  them, the largest duplicated code, the dependency cycles and the most coupled
  files, as a report with no edit.
- `map-repo` maps a repository for orientation: its languages and size, the
  files where complexity concentrates, and how those files connect to the rest,
  as a report with no edit.

`work-graph` is a shared skill, not one you invoke. It defines the work-graph
format that `plan-work` writes and `execute-work` runs, and holds the script
that checks a work graph and runs its nodes (`start`, `keep`,
`decide`, `approve`, `log`, `brief`, `report`), with each commit pushed.
`plan-work` and `execute-work` load it.

The plugin is published in the
[act101 marketplace](https://github.com/act101-ai/act101). In Claude Code on
Linux, macOS and Windows (x86_64) it needs no separate install: on first start
it downloads the `act-lite` release that matches the plugin version, checks its
SHA-256, and keeps it in the plugin data directory. If `act-lite` of that
version is already on your `PATH`, the plugin uses it. The first start needs
network access, and `curl` on Linux and macOS. For Codex and OpenCode, install
`act-lite` on your `PATH` first (see [Install](#install)).

For Claude Code:

```bash
claude plugin marketplace add act101-ai/act101
claude plugin install act-lite@act101-marketplace
```

For Codex:

```bash
codex plugin marketplace add act101-ai/act101
codex plugin add act-lite@act101-marketplace
```

For OpenCode, keep act-lite's skills in a separate config directory. This
preserves any act101 skills in the default OpenCode directory:

```bash
git clone --depth 1 https://github.com/act101-ai/act101.git act101-marketplace
mkdir -p ~/.config/opencode/act-lite/skills
cp -R act101-marketplace/plugin-act-lite/skills/. ~/.config/opencode/act-lite/skills/
```

Save this as `~/.config/opencode/act-lite/opencode.json`:

```json
{
  "mcp": {
    "act-lite": {
      "type": "local",
      "command": ["act-lite", "mcp", "serve"],
      "enabled": true
    }
  }
}
```

Launch OpenCode with that config directory:

```bash
OPENCODE_CONFIG_DIR="$HOME/.config/opencode/act-lite" opencode
```

OpenCode also loads your ordinary global MCP config. This installation leaves
act101's skill files in place.

## License

act-lite is licensed under the MIT license; see [LICENSE](LICENSE).
Third-party grammar licenses are listed in [NOTICE](NOTICE).
