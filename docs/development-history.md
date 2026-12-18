# Development history

1. The original MPV scripts played video after sign-in. Startup ordering and visible desktop gaps remained unpredictable.
2. A native launcher supervised MPV at logon. Player initialization and competition with Explorer still affected the first visible frame.
3. Native GDI experiments compared 10 and 15 fps. The 1440p 10 fps choice reduced traffic. Catch-up skipping lost images under load. Sequential playback preserved the sequence at the cost of longer runs. Live mapped diagnostics made incomplete runs measurable.
4. Read intervals dominated the recorded raw sign-in trace. Independent lossless XPRESS-Huffman blocks reduced the 1440p file by about 70%. SHA-256 comparisons matched the deployed launcher, player and data to the 1440-xpress experiment. See [measurements](benchmarks.md).

Evidence includes the original launcher notes, Phase 2 README, Phase 3 report, Phase 4 comparison and logon traces, and operator restart observations. Private originals stay outside this tree.
