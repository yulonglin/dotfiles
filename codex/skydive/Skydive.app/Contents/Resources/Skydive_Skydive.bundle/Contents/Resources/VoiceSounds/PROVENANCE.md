# Voice toggle cues

[Hugo Verweij](https://openai-corpws.slack.com/archives/C0CFP0M9RKL/p1796442355445659)
provided shorter versions of the bidi sounds.
We trimmed them further and converted them to CAF for Skydive’s voice cues.

| Bundled file | Original WAV | Frames kept | Original SHA-256 |
| --- | --- | ---: | --- |
| `start.caf` | `Voice Mode Short 261113 copy.wav` | 33613 | `7bf27244cd5857275bede68c727214a9db95d4583e41c4b21907385ae3266e0f` |
| `end.caf` | `Voice Mode End Short 261116.wav` | 35953 | `c96317a87344531938800fc202548514d37f39fbb3345fc6043971178e770bd3` |

Keep the specified number of stereo frames at 48 kHz, then encode the trimmed
24-bit PCM with `afconvert -f caff -d aac -b 160000 -u dmod 2 input.wav output.caf`.

Skydive registers both cues as UI sounds using `SystemSoftware.SystemSound`.
