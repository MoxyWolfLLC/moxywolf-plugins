# UI kits

The one list `/gstack-design` reads when it names a product's component kit (XE-081). The command holds the rules for choosing; this file holds the facts. A license is written as it was read on the date beside it. A kit or accent whose line doesn't say MIT with a date is not introduced to a product. Only free tiers are used: every source here that has a paid tier is marked, and nothing from one is added without a spend decision.

## Kits

| Name | Source | License (read) | Install | For | Paid tier |
|---|---|---|---|---|---|
| affectUI | https://github.com/flohoeller/affectui | MIT (2026-12-23) | `npx shadcn@latest add https://www.affectui.com/r/<item>.json` | A repository with no Tailwind. Each item is one `.tsx` file with its styles inside. Agent interface pieces: tool calls, approvals, loaders. | Yes, affectUI Pro |
| beUI | https://github.com/starc007/ui-components | MIT (2026-12-23) | `npx shadcn@latest add @beui/<item>` | A product on shadcn. Animated components, blocks and agent chat pieces through the shadcn registry. Pairs with EvilCharts. | Yes, beUI Pro |
| EvilCharts | https://github.com/legions-developer/evilcharts | MIT (2026-12-23) | `npx shadcn@latest add https://evilcharts.com/r/<item>.json` | Charts for a product on shadcn, built on Recharts. The chart library beUI is paired with. | None seen |
| BoardUI | https://github.com/BoardUI/boardui | MIT (2026-12-23) | `npx boardui@latest add <component>` | New agent dashboards in a repository with Tailwind. A whole system: tokens, type scale, components on React Aria. | Yes, BoardUI Pro |

## Accents

At most one per screen, apart from the kit.

| Name | Source | License (read) | Install | For | Paid tier |
|---|---|---|---|---|---|
| libraries.dev | https://github.com/jakubantalik/libraries.dev | MIT (2026-12-23) | `npm install <package>` | One effect around an existing element: a border beam, thinking orbs, a bot avatar. | Yes, Studio |
| Bencho | https://github.com/cabralorenzo/bencho | MIT (2026-12-23) | `cp -r blocks/<block> src/components/<block>` from a clone of the source, then `npm install framer-motion lucide-react` | One small interaction block: hover, drag, press, swipe. | Yes, Bencho Pro |

## Ideas only

Nothing from these is installed, run or copied. They are credited because rules in the command came from studying them.

| Name | Source | Status | What the command took |
|---|---|---|---|
| HorizonX AI UI Context Contract | https://horizonx.so/open-source | ideas only, none of its text copied; its page bars redistribution | The areas of the Phase 1 contract |
| Transitions.dev | https://transitions.dev/ | ideas only, license not read | The motion house rule |

The licenses above were read on 2026-12-23 from each repository's page. Read a source's license again before the date here is trusted for a new use, and change the date when you do.
