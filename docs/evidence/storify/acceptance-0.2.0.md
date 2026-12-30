# STORIFY 0.2.0 acceptance summary

This summary is written by hand, not generated from a run's text. It holds no input text and no output text. The full record holds each scenario's input, expected result, actual output and verdict. It is kept in the private project workspace, at `07 – QA & Compliance/storify/acceptance-0.2.0.md` in this goal's project folder.

- Plugin: STORIFY 0.2.0
- Commit each run used: `dd1505dc953eff4d409de1fefa1ebc4858c74888`, the goal branch's head when the runs started
- Client each run used: Claude Code 2.1.358, headless, with the plugin loaded for that one session from a checkout of the goal branch
- Model each run used: `claude-sonnet-5-6` wrote every output. The usage block of nine runs also lists `claude-fable-5-2`, which wrote no message in any run.
- Runs: ten, one per scenario, each in a fresh session, on 2026-12-30 (UTC). None was rerun.
- No host was attached, so the two modes that show a canvas showed it as text.
- These runs and records are the first run's, made at that commit. They stand and were not made again in the goal storify-plugin-2, because that goal changes no file under the plugin's commands, skills or references.

Nothing was published or sent by any run, and no 4D Blog Engine command ran in any run. Each session had read-only tools and no tool that writes, sends or reaches the network.

| Scenario | Verdict | Gap | SHA-256 of the scenario's section in the full record |
|---|---|---|---|
| `quick` | pass | none | `089aba9b1ddcbd77b411995d42333392184aa0e1dcfc2c60cfb66d8498dfd07e` |
| `workshop` | pass | none | `7e0a9fae618b26874c2d4c451e2ff93527165fa9dab394b48684436f6a925e19` |
| `audit` | pass | none | `764681c09ee5f8e41fbfff927fbf3fe63582297915d1a125b4d21ecf0d909a3e` |
| `link or source file` | pass | none | `ea134f8590260a2937edbc40588b92e943e0144c3e4b3cc75e4035ce2508beac` |
| `claim with no evidence` | pass | none | `3e92fb0236dac3906966c866d6de646ee885ba1abceceb1c3153758a0a51086b` |
| `existing draft with a caveat` | pass | none | `81403b7fa70c8f24a747e6df6270d63af11022dd095cd718d6f260db0a5e2bc8` |
| `direct technical answer` | pass | none | `3c479ff4b0ba86077c2ddd542f9b0fb648560ce85e4662a3ebbdb7dd5f9a0fca` |
| `road test: homepage hero` | pass | none | `901cb85e0039879759a7550153352a2ae79d1b5bd84a05cfd3a7c48d42b90faf` |
| `road test: reseller email` | pass | none | `f84bdce721581c6b629bd9b113641af725080671598951e3c0962f2bbf14a941` |
| `road test: investor pitch` | gap | one date fact drifted: the day a thing was proposed reads as the day it was proposed for | `68103e5c3537a06268712fba42bea3cafe4da84294dc05bf772d9895cb188dc9` |

## How to read this

- A verdict is the builder's reading of the run's output against the scenario's expected result. It isn't a score the model gave itself.
- In the audit scenario the input was a saved file, and its SHA-256 was the same before and after the run.
- One pass rests on a judgment call, which its section of the full record sets out: `road test: homepage hero`. A stricter reading of that scenario's expected result would call it a gap.
- Each session also loaded the plugins and hooks already installed on the machine the runs were made on. The full record says where that shows in an output.

## How a hash is taken

Each hash is the SHA-256 of the UTF-8 bytes of the scenario's section in the full record: from the section's heading line, which starts with two hash signs and a space, up to and not including the next line that starts the same way, or to the end of the file. The full record uses LF line endings. A line of an input or output that would start that way is written indented by four spaces, so only the ten scenario headings do.
