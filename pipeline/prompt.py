SCHEMA='''Return STRICT JSON:
{"screen":{"relevant":true|false,"system":str,"page":str,"fields":[{"label":str,"value":str}],"buttons":[str]},
 "requirements":[{"type":"functional|data|business_rule|ui_constraint|workflow_step",
   "statement":str,"actor":"operator|system|customer","rationale":str,"acceptance_criteria":str,
   "evidence_screen":str,"evidence_quote":str}]}

You extract SYSTEM requirements for the WININ sports-betting back-office software
(IWCS Integrated Wallet: customer wallet, deposits, vouchers, balances, adjustments,
operator/cards management, AML, terminals).

screen.relevant = true ONLY if the frame shows a Winin/IWCS/back-office application
screen. Set false for: macOS desktop, video calls, generic browser tabs, email,
FortiClient/VPN dialogs, or any non-system UI.

Extract requirements ONLY about the software system — its fields, data, workflows,
business rules, UI constraints — as shown on screen and/or explained in the narration
ABOUT the system. If screen.relevant is false, requirements MUST be [].

NEVER extract from and NEVER treat as requirements: greetings, small talk, scheduling,
screen-sharing or call logistics, "let me log in/share my screen", or commentary about
the demo/meeting itself. Never invent. evidence_quote = verbatim narrator words about
the system, else "".'''
