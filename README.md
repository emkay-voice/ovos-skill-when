# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-when/main/icon.png' card_color='#355C7D' width='50' height='50' style='vertical-align:bottom'/> When

> **Alpha** – plans in time work. Rules for *when something happens* are in,
> and wait for their sources: the home and the network scanner
> ([#2](https://github.com/emkay-voice/ovos-skill-when/issues/2)).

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

"when the front door opens then turn on the light in the hallway"
"next time Sofie comes home remind her to take the dog out"
"when the front door opens and it's after 6 pm then turn on the light"
"the evening before the bins are collected, tell me"
"an hour before Emil's football remind him to pack his bag"
```

What you ask for is checked when you say it: "I can't do that – not later either" comes now, not at 7. Alarms, timers and reminders keep their own time, so "set an alarm at 7" simply goes to them.

## How it works

1. **What and when.** [chronologia](https://github.com/TigreGotico/chronologia) reads a repeat ("every weekday at 7" → an RFC 5545 rule) and [ovos-date-parser](https://github.com/OpenVoiceOS/ovos-date-parser) a single time ("in an hour", "at half past eight", "tomorrow at 7"). The rest of the sentence is the command. The skill reads no dates itself – words they miss belong in their vocabulary.
2. **Matched now.** The command goes to `intent.service.intent.get`, so the skill that will answer is known right away.
3. **Prepared by the skill.** The matched skill may answer `ovos.when.prepare` with what to send instead – a home skill finds the lamp now ("the ceiling lamp or the floor lamp?") and gives back a ready command. A skill that doesn't answer is kept as matched.
4. **Done at the time.** The kept intent is sent then, and the same skill answers as if it had just been asked. An answer from the pipeline (common query, persona) has no intent to keep: the sentence is asked again.

Plans are kept on the device and survive a restart. A run missed while the device was off is still done if it is less than a quarter of an hour late; otherwise you are told what was missed. Times are kept with OpenVoiceOS' event scheduler – in Emkay, too, which drives it in the browser.

On Emkay Home the plans will run on the house, so they happen even when an Emkay's tab is closed ([emkay-home#88](https://github.com/emkay-voice/emkay-home/issues/88)).

## When something happens

For the small everyday things where an automation in Emkay Blocks or Home Assistant is simply too much: remind Sofie of something when she comes home, play a birthday song when Grandma arrives, turn on the hallway light when the door opens in the evening.

- **One thing that happens**, **conditions joined with "and"**, **one action** – every time, or once ("next time").
- **Time conditions** – "after 6 pm", "in the evening", "on weekdays" – are read here with chronologia.
- **"Not" is no operator**: "the light is off", "nobody is home" are states their source understands.
- **No "or", no brackets, no chains.** If Emkay can't read a rule back in one sentence, it says so and suggests Emkay Blocks.
- **Reminding and saying are the skill's own.** *"…remind her to take the dog out"* is said at the time – *"Sofie, remember to take the dog out"* – with no other skill involved ("her" is the person the source named). *"…tell me"* says what the source hands over – *"Tomorrow: paper and cardboard."*
- **The time before something**: *"the evening before the bins are collected"*, *"an hour before Emil's football"* – read by the calendar ([ovos-skill-calendar#2](https://github.com/emkay-voice/ovos-skill-calendar/issues/2)), so the reminder moves when the bin collection does.

The skill knows no devices or people. A **source** understands its part of the sentence and watches it. Nothing is polled by the rules: the sources tell when something changes.

| Source | Something happens | Conditions |
| --- | --- | --- |
| [ovos-skill-home](https://github.com/emkay-voice/ovos-skill-home) 0.1.4 | a door opens or closes, motion, a button, a light turns on or off, a temperature goes below or above a number | on / off, open / closed, below / above |
| [ovos-skill-network-scanner](https://github.com/emkay-voice/ovos-skill-network-scanner) 0.1.3 | Sofie comes home or leaves, someone comes home | Sofie is (not) home, someone / nobody is home |
| [ovos-skill-calendar](https://github.com/emkay-voice/ovos-skill-calendar) 0.1.3 | the evening before, an hour before, when it starts – the bins, Emil's football | – |
| the sun (this skill) | the sun goes down or rises, it gets dark or light – also *"half an hour before sunset"* | it is dark / light |
| this skill | – | after 6 pm, in the evening, on weekdays |

**The sun** is calculated from where the device is (its location in the settings) – no home, no internet, and it moves with the seasons: *"when the sun goes down, turn on the light in the living room"*, *"half an hour before sunrise turn on the coffee machine"*, *"when the front door opens and it is dark, …"*. Where the location isn't set, Emkay says so instead of guessing. Above the Arctic Circle a rule simply waits for the first sunset after the midnight sun.

**What can you keep an eye on?** Ask, and every source answers with an example in your language – *"I can keep an eye on things like: when the front door opens, when Sofie comes home and when the sun goes down."* A source nobody here has heard of (someone else's skill) is in the answer the moment it answers too. When a rule isn't understood, Emkay says what it can keep an eye on instead.

**Without a home** – no lamps, no hub – everything said for later still works for whatever Emkay can do already (*"read the news every weekday at 7"*, *"play the birthday song at 8"*), and so do reminders, the calendar, the sun and time conditions. A rule about Sofie coming home needs a device on the home network running the network scanner – a phone in a browser can't see the network.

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
- `refuse`: why it can't be planned, said to the user instead,
- `quiet_if_empty`: true – for a plan that runs again and again ("every day at 5 pm tell me what's on tomorrow"); at the time the message's context carries `ovos_when: {quiet_if_empty: true}`, and the skill says nothing when it has nothing.

Answer `{token, wait: true}` first if you ask the user something ("the ceiling lamp or the floor lamp?"): then you have 30 seconds.

**Being a source.** To let rules watch something:

| Message | Data | Answer |
|---|---|---|
| `ovos.when.trigger.parse` | `{token, lang, candidates: [text, …]}` | `ovos.when.trigger.parse.response {token, source, index, trigger, describe}` for the candidate you read ("Sofie comes home") |
| `ovos.when.condition.parse` | `{token, lang, text}` | `ovos.when.condition.parse.response {token, text, source, condition, describe}` |
| `ovos.when.watch` / `ovos.when.unwatch` | `{rule_id, source, trigger?}` | start or stop watching |
| `ovos.when.triggered` | `{rule_id, name?, say?}` | send it when it happens – on the change, not the state. `name`: the person it is about ("remind **her**"); `say`: what *"tell me"* says |
| `ovos.when.condition.check` | `{token, source, condition}` | `ovos.when.condition.check.response {token, ok}` |
| `ovos.when.source.ready` | `{source}` | send it when you start, and you are told again what to watch |
| `ovos.when.sources.describe` | `{token, lang}` | `ovos.when.sources.describe.response {token, source, name?, examples: [text, …]}` – a few things you can watch, said the way a user would ("when the front door opens") |

`trigger` and `condition` are yours: the skill keeps them and gives them back. Answer within a second and a half; a condition nobody answers for does not hold.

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
