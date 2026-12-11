# Preface {#preface}

## Purpose of this text

This text introduces Microsoft Active Directory to a reader who has never administered it. It
has two aims. The first is general: to explain, in a deliberate order, the concepts on which
every Active Directory environment rests: directories, domains, security principals,
authorization, Kerberos authentication and the identities under which services run. The second
is particular: to prepare the reader for **AD-01 Cerberus**, the first scenario family of the AD
Cyber Range, an engineering platform that builds disposable, isolated Active Directory
laboratories for authorized identity-security training.

The two aims are pursued together. Each concept is first presented on its own terms and then
located in the Cerberus laboratory, so that the reader who later connects to the laboratory
recognizes every machine, object and configuration they meet.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and
removed. It does **not** contain the solution to the Cerberus exercise: it does not name the
identity that is exposed in the laboratory, it gives no commands or tools for attacking it, and
it does not describe the path to the laboratory's target resource. The exercise is an
assessment of the reader's own reasoning; a written solution would remove its value. Every
statement about the laboratory in this text is drawn from material the platform already
publishes to students: the briefing, the engagement contract and the public description of the
family's topology.

## Intended reader and prerequisites

The text assumes no prior knowledge of Active Directory or of Windows Server administration.
It does assume:

- familiarity with the basic vocabulary of IP networking: an IP address, a subnet, a port, the
  difference between TCP and UDP, and the role of a default gateway;
- the ability to use a Windows workstation as an ordinary user;
- a general notion of what encryption and a cryptographic hash are. Chapter 9 restates the
  properties it needs.

## Organization

The text is divided into five parts.

- **Part I, Identity and the Directory** (Chapters 1 to 7), defines identity, explains what a
  directory service is, and describes the logical and physical structure of Active Directory,
  the security principals it stores, the model by which access is granted, and the policies
  that govern passwords.
- **Part II, Authentication** (Chapters 8 to 10), explains how a principal proves its identity
  on the network. It covers NTLM briefly and Kerberos in depth, and closes with Service
  Principal Names, the mechanism that connects Kerberos to the services it protects.
- **Part III, Service Identities** (Chapters 11 and 12), studies the accounts under which
  applications run and the three generations of solutions Windows offers for managing them.
- **Part IV, Risk and Defense** (Chapters 13 to 15), explains how a poorly managed service
  identity becomes an exposure, how that exposure is observed in audit data, and how it is
  removed without disrupting the service that depends on the identity.
- **Part V, The Cerberus Laboratory** (Chapters 16 to 18), describes the laboratory's
  architecture, the sequence in which it is built and the engagement the student carries out
  in it.

A glossary, a reference table of ports and audit events, the answers to the review questions
and a list of primary sources close the text.

## How to read this text

The chapters build on one another and are intended to be read in order. Each chapter opens with
its learning objectives and closes with a summary and a set of review questions. The answers to
the review questions are in Appendix C. Attempt each question before consulting the answer.

## Typographical conventions

- `Monospaced text` denotes a literal value: an object name, an attribute, a command, a
  file path or a protocol field.
- *Italic text* marks a term at the point where it is defined. The glossary repeats every such
  definition.
- Distinguished names, account names and domain names in examples belong to the laboratory's
  fictitious organization. Domains use the `.test` top-level domain, which RFC 2606 reserves
  for testing and which never resolves on the public Internet.

Four kinds of framed paragraph appear in the text:

> **Definition.** A precise statement of a term that later material depends on.

The definition box above is followed by three others:

> **Key point.** A conclusion the reader should retain after the chapter is finished.

Key points summarize; definitions introduce. The remaining two boxes relate the material to
practice:

> **In the lab.** Where the concept appears in the Cerberus laboratory.

The last kind marks a frequent misunderstanding or an operational risk:

> **Caution.** A frequent error of understanding or of operation.

## A note on versions

The Cerberus laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its
workstation. Unless a statement is qualified, it applies to those versions. Microsoft changes
the defaults of its authentication protocols over time; where a default is known to be in
transition, the text says so and the reader should consult the current vendor documentation
listed in Appendix D.
