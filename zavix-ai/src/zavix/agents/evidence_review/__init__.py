"""Agent 04 - Evidence Reviewer.

Independently checks each claim from the other agents against the evidence it
cites: does the citation exist, was it known at the time, is it the current
version, is it only a media report, do the numbers match (including the
arithmetic), is there a made-up confidence figure, do claims contradict each
other. Each claim is released, qualified, withheld or rejected. Rule-based, no AI.
Agreement between agents is never treated as evidence.
"""

AGENT_NAME = "04-evidence-review"
AGENT_VERSION = "0.1.0"
