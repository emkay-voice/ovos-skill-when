# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-when/main/icon.png' card_color='#355C7D' width='50' height='50' style='vertical-align:bottom'/> When

> **Alpha** – the first version: plans in time work; rules for *when something
> happens* come next ([#2](https://github.com/emkay-voice/ovos-skill-when/issues/2)).

[![PyPI version](https://img.shields.io/pypi/v/ovos-skill-when.svg)](https://pypi.org/project/ovos-skill-when/)

Say it now, have it done later. Anything the assistant can do when you ask, it can do at a time you choose – once, or again and again. For you there is no difference between a lamp, a speaker and the weather. Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

[![Build](https://github.com/emkay-voice/ovos-skill-when/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-when/actions/workflows/publish.yml)

## Examples

```
"turn on the heat in the car in an hour"
"set the living room to 21 degrees at 8"
"tell me the weather every weekday at 7"
"play the radio on Saturday at 9"
"turn on the light in the kitchen every Monday and Thursday at 5 pm"

"what have you planned?"
"cancel the heat in the car"
"skip it tomorrow"
"move it to half past six"           just the next time – "I'm leaving earlier today"
"cancel all plans"                   asks first
```

What you ask for is checked when you say it: "I can't do that – not later either" comes now, not at 7. Alarms, timers and reminders keep their own time, so "set an alarm at 7" simply goes to them.

## How it works

1. **What and when.** [chronologia](https://github.com/TigreGotico/chronologia) reads a repeat ("every weekday at 7" → an RFC 5545 rule) and [ovos-date-parser](https://github.com/OpenVoiceOS/ovos-date-parser) a single time ("in an hour", "at half past eight", "tomorrow at 7"). The rest of the sentence is the command. The skill reads no dates itself – words they miss belong in their vocabulary.
2. **Matched now.** The command goes to `intent.service.intent.get`, so the skill that will answer is known right away.
3. **Prepared by the skill.** The matched skill may answer `ovos.when.prepare` with what to send instead – a home skill finds the lamp now ("the ceiling lamp or the floor lamp?") and gives back a ready command. A skill that doesn't answer is kept as matched.
4. **Done at the time.** The kept intent is sent then, and the same skill answers as if it had just been asked. An answer from the pipeline (common query, persona) has no intent to keep: the sentence is asked again.

Plans are kept on the device and survive a restart. A run missed while the device was off is still done if it is less than a quarter of an hour late; otherwise you are told what was missed. Times are kept with OpenVoiceOS' event scheduler – in Emkay, too, which drives it in the browser.

On Emkay Home the plans will run on the house, so they happen even when an Emkay's tab is closed ([emkay-home#88](https://github.com/emkay-voice/emkay-home/issues/88)). Next: rules for *when something happens* – "when Sofie comes home, remind her to take the dog out" ([#2](https://github.com/emkay-voice/ovos-skill-when/issues/2)).

## Hearing and seeing what's planned

Ask "what have you planned?" – the next plans are said and shown on the screen. The control panel's **Planned** page (under Home) lists them, can skip the next run or cancel one, and plan something new by typing it as you would say it.

## Settings

In the control panel:

| Setting | Default | |
|---|---|---|
| Show the plans on the screen | on | and a short note when one has been done |
| Say "As planned" before doing it | off | otherwise it is just done, as if you had asked right then |

`time_owners` in the skill's `settings.json` lists the skills that keep time themselves and get the whole sentence (alarms, timers, reminders).

## For skill makers

On the bus:

| Message | Data | Answer |
|---|---|---|
| `ovos.when.add` | `{utterance, lang?}` – what and when, as said | `{ok, plan, text}` or `{ok: false, error, text}` |
| `ovos.when.list` | – | `{plans}` |
| `ovos.when.cancel` | `{id}` | `{ok}` |
| `ovos.when.skip` | `{id}` – leave out the next run | `{ok}` |
| `ovos.when.changed` | `{plans}` | sent when plans change |
| `ovos.when.done` / `ovos.when.failed` | `{plan, error?}` | sent when a plan has run or was missed |
| `ovos.when.prepare` | `{token, skill_id, utterance, lang, kind, message}` | to the matched skill, see below |

**Preparing a command.** When a plan is made, the skill that will answer gets `ovos.when.prepare`. To do the work now instead of at the time – find the device, ask "which one?" – answer `ovos.when.prepare.response` within a second and a half with the same `token` and any of:

- `message`: `{type, data}` – what to send at the time instead of the matched intent,
- `describe`: what you will do, in the user's language ("turn on the heat in the car"),
- `refuse`: why it can't be planned, said to the user instead.

## Languages

English and Danish, and Emkay's other languages – Swedish, Norwegian Bokmål, German, Dutch, French, Spanish, Italian, Portuguese (Portugal and Brazil), Catalan, Galician and Basque – machine translated. Corrections are very welcome, here or via [OVOS Localize](https://openvoiceos.github.io/ovos-localize/).

## Category
**Productivity**

## Tags
#plans #later #routines #scheduling #smarthome

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-when/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
