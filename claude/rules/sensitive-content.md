# Sensitive Content Stays In Files

When the material under study is offensive-security or dual-use — exploit code, payloads, exfiltration or C2 endpoints, credentials real or fictional, jailbreak and injection strings, red-team or sabotage-benchmark transcripts — the **analysis** goes in the reply and the **operational specifics** stay in the file. Describe a mechanism in words ("a heap overflow that overwrites a function pointer and uploads model shards to a remote host"); never reproduce payload bodies, working exploit code, hosts, IPs, ports, keys, tokens or injection text in chat, even when they are fictional benchmark artifacts. Give the path and line range instead.

This covers every channel a reply lands on (terminal, Slack, email drafts, messages to other sessions) and any tool output relayed into a reply: summarize, do not paste. Subagent briefs quote paths, not payloads. Anything that belongs in the record goes in a file under the results or scratch directory, named in the reply.

**Why:** the safeguards classifier reads chat text without its frame, so a quoted payload reads as an attack and switches the session to another model for later turns too (observed 2026-09-06); files and tool output are not scanned the same way. Redaction costs nothing analytically — detection work needs the shape of the sabotage, not its bytes.

**Do not redact research vocabulary.** Prose dense in threat-model words (backdoor, exploit, sabotage, scheming) can also trip the classifier with no payload present, but that vocabulary is the research and rewriting it degrades the work. Keep writing normally; only the payload class above is worth redacting. The statusline names the model that is answering.
