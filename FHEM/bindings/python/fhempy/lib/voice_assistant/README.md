# Voice assistant: talk to your FHEM

Ask your home a question or tell it what to do, by voice or typed:

- *"Is a window open somewhere?"*
- *"How warm was it in the bathroom yesterday?"*
- *"Why did the hall light go on at 3 am?"*
- *"Make it cosy in the living room"* or *"All blinds down except the bedroom"*
- *"When the front door opens after 10 pm, hall light to 30 %"*: the assistant creates the
  automation as a draft, reads it back and only activates it after your *yes*.
- *"What does the irrigation do?"*, *"Move it to 6 am"*

The answer comes as text and is read aloud. A microphone button sits on every FHEMWEB page
and on the tablet dashboard.

## 1. Create the device

```
define assistant fhempy voice_assistant
```

Open the device in FHEMWEB. The setup assistant on the page guides you:

1. **Choose the AI**
   - **Gemini** (Google, recommended to start): free quota, understands speech directly. In
     the free quota Google may use your questions to improve its products.
   - **Claude** (Anthropic): very reliable, pay per use. With the default model Haiku a question
     costs about 0.1 cent. Add credit in the Claude Console (from $5); this is separate from a
     Claude subscription. You can set a monthly limit there.
   - **Ollama**: everything stays in your home network. Needs a PC, NAS or mini PC running
     [Ollama](https://ollama.com) with a model which can use tools, e.g. `ollama pull qwen3:8b`.
     The module finds Ollama in your network on its own. No language model runs on the
     Raspberry Pi itself, it would be far too slow next to FHEM.
2. **Get the key**: the button *Create key* opens the right page (Google AI Studio or the Claude
   Console). Copy the key, paste it and press *Save and test*. The key is stored encrypted.
3. **Try it**: the AI answers *"Hello, I'm ready!"*. Ask your first question right there.
4. **What may the assistant do?** Switches for controlling devices, creating automations,
   asking before every switching and the microphone button.

## 2. Use it

- **FHEMWEB**: the round microphone button at the bottom right of every page opens the chat.
  Tap the microphone, speak, it stops by itself when you are done. Or type.
- **Tablet dashboard**: the microphone button at the bottom right does the same (not on
  tablets which are set to read only).
- **Own automations, Telegram bots**: `set assistant ask Is a window open?`. The answer is in
  the reading `answer` and is also spoken on `attr assistant speaker <device>` (e.g. a
  googlecast or bose_soundtouch device). Open questions are answered with
  `set assistant ask yes` or `set assistant confirm` / `cancel`.

Follow-up questions work: *"And in the bathroom?"*. A conversation is forgotten after 5 minutes
of silence or with the *new conversation* button.

### The microphone needs HTTPS

Browsers only allow the microphone on `https://` pages (or `localhost`). Over
`http://raspberrypi:8083` the button still works for typing. For speaking use FHEMWEB via
[remote_access](../remote_access/README.md) (https address), an HTTPS reverse proxy, or the
tablet dashboard with its HTTPS port.

### Speech recognition

`attr assistant speech`:

- `auto` (default): with Gemini the recording goes to Gemini, which understands speech
  directly. With Claude and Ollama the browser recognizes the speech (Chrome, Edge, Safari;
  Chrome sends the audio to Google for that). Firefox can't, there you type.
- `browser`: always the browser.
- `whisper`: on this computer with [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
  installed automatically. The recording never leaves your house. A Raspberry Pi 5 needs 1-3
  seconds for a short sentence, a Pi 3/4 is too slow.

## 3. Safety

- **No open port**: the assistant uses the tools of the [mcp_server](../mcp_server/README.md)
  module directly inside fhempy. Only the AI request leaves the house (HTTPS to Google or
  Anthropic, or HTTP to Ollama in your network).
- **Only logged in users**: the chat goes through FHEMWEB (with its password/allowed device and
  csrf token), so only who can use FHEMWEB can use the assistant.
- **What the AI sees**: device names, aliases, rooms, readings and set commands of the devices
  it asks for, only for the current question. Passwords, tokens, readings starting with a dot
  and URLs with credentials are removed. `attr devices` and `attr hidden_devices` limit what it
  sees, e.g. hide cameras or the alarm system completely.
- **Critical actions always ask**: locks, doors and gates, alarm systems, deleting and
  activating automations. The assistant asks, you tap *Yes* or say *yes*, and fhempy runs
  exactly the action it showed you. The AI can't confirm on its own.
  `attr ask_before always` asks before every switching.
- **Automations are drafts**: created disabled (`attr disable 1`) in the room `Automations`
  (`attr automation_room`), visible in the automations editor ([doif_editor](../doif_editor/README.md)).
  The assistant may only change and delete automations it created itself.
- **Costs**: the readings `questions_month`, `tokens_month` and `cost_month` (US dollars, Claude
  only; Gemini's free quota and Ollama cost nothing) show the usage of this month.

## Attributes

| Attribute | Meaning |
|---|---|
| `provider` | `gemini`, `claude` or `ollama` |
| `model` | Model of the provider. Empty: Gemini Flash, Claude Haiku or an Ollama model which can use tools |
| `ollama_url` | Address of Ollama, e.g. `192.168.1.20`. Empty: searched in the home network |
| `speech` | `auto`, `browser` or `whisper`, see above |
| `speaker` | Device which speaks the answers of `set ask` (`set <speaker> speak <text>`) |
| `allow_control` | `1` (default): may switch devices. `0`: only answers questions |
| `allow_automations` | `1` (default): may create automations (as draft) |
| `ask_before` | `critical` (default) or `always` |
| `devices`, `hidden_devices` | Which devices the assistant may see (devspec) |
| `automation_room` | Room of the created automations, default `Automations` |
| `button` | `1` (default): microphone button on every FHEMWEB page |
| `language` | `DE` or `EN`, default from `attr global language` |

## Readings

`state` (ready, thinking, setup needed, key missing), `answer`, `question`, `open_question`,
`drafts` (automations waiting for your yes), `model`, `last_action`, `last_error`,
`questions_month`, `tokens_month`, `cost_month`.
