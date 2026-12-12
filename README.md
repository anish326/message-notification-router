# Message Notification Router

Which WhatsApp messages need an interruption? This Python project assigns **Notify**, **Digest** or **Mute** to each message in an offline dataset. It explains the decision using message content, sender history, group context and past interactions.

## Try the five-message demo

Run from the project root in a fresh Python environment. The generator writes sample files under `dataset/` and can overwrite existing inputs.

```sh
python -m pip install -r requirements.txt
python generate_mock_dataset.py
python agent_cli.py run
```

The terminal dashboard shows each decision. Open `output.csv` for the reason, confidence score and supporting message IDs. For example, a verified business update goes to the digest, while repeated forwards from a frequently ignored sender are muted.

Run `python server.py` for the local web interface or `python agent_cli.py --help` for more commands.

## How it works

- `src/data_loader.py` reads the CSV tables. `src/context_builder.py` assembles relevant interaction history.
- `src/multimodal.py` uses supplied text when available. For raw images or voice notes, install EasyOCR or openai-whisper as needed. Whisper also needs FFmpeg. Models may download on first use.
- `src/router.py` applies routing rules. Scores are heuristics. This version runs offline on exported data and has no live WhatsApp connection.

Built for HackerRank Orchestrate. The demo uses synthetic messages.
