# Preface {#preface}

## Purpose of this text

A Windows domain gives every person one identity, held in one directory. Yet every computer that
joins the domain keeps a second, older system of identity of its own: a private database of
accounts, and a private group whose members control the machine completely. This text studies that
second system, its relation to the first, and what happens to an organization's security when
nobody manages it.

It has two aims. The first is general: to explain local accounts, logon sessions, access tokens
and remote administration precisely enough that the reader can say, for any identity and any
computer, what that identity can do there and why. The second is particular: to prepare the reader
for **AD-03 Echo**, the third scenario family of the AD Cyber Range, an engineering platform that
builds disposable, isolated Active Directory laboratories for authorized identity-security
training.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and removed. It
does **not** contain the solution to the Echo exercise: it does not say which account, computer or
setting is at fault in the laboratory, it gives no commands or tools for exploiting such a fault,
and it does not describe the path to the laboratory's target resources.

Every statement about the laboratory is drawn from material the platform publishes to students: the
briefing, the engagement contract and the public description of the family's topology. The text was
written before the laboratory was built. It describes a design, not an observed run.

Examples outside the laboratory boxes use invented computers, such as `srv-a`, and invented accounts,
such as `localadmin`. They illustrate a mechanism and hint at nothing.

## Intended reader and prerequisites

The text assumes the material of the platform's first study text, *Active Directory Fundamentals*,
which is cited here as *Fundamentals*. In particular, the reader should already be able to explain:

- the difference between authentication and authorization (*Fundamentals*, Chapter 1);
- security identifiers, groups and the access token (*Fundamentals*, Chapter 5);
- how share and file permissions combine, and how auditing is configured (*Fundamentals*, Chapter 6);
- what an NT hash is, and how NTLM and Kerberos differ (*Fundamentals*, Chapters 8 and 9);
- the difference between an observation, a hypothesis and a proof (*Fundamentals*, Chapter 14).

What a chapter needs from these is restated in a sentence or two, not taught again.

## Organization

The text is divided into four parts.

- **Part I, Identity on One Computer** (Chapters 1 to 3), describes the local account database, the
  local groups that confer control of a computer, and the difference between a local identity and a
  domain identity that happen to look alike.
- **Part II, Logons, Tokens and Remote Administration** (Chapters 4 to 6), follows an identity from
  the moment it logs on to the moment a process acts with administrative power, first at the
  computer itself and then across the network.
- **Part III, Risk and Defense** (Chapters 7 to 11), explains why a credential shared between
  computers removes the boundary between them, and studies the defenses: Windows LAPS, separate
  administrative accounts, the events that show local administration, and a remediation that keeps
  legitimate support working.
- **Part IV, The Echo Laboratory** (Chapters 12 to 14), describes the laboratory's architecture, the
  sequence in which it is built and the engagement the student carries out in it.

A glossary, reference tables, the answers to the review questions and a list of primary sources
close the text.

## How to read this text

The chapters build on one another and are intended to be read in order. Each opens with its learning
objectives and closes with a summary and a set of review questions, whose answers are in Appendix C.
Attempt each question before consulting the answer.

`Monospaced text` denotes a literal value, and italic text marks a term where it is defined. The
framed paragraphs are those of *Fundamentals*: definitions, key points, notes on where a concept
appears in the laboratory, and cautions about frequent errors.

## A note on versions

The Echo laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its
workstation. Unless a statement is qualified, it applies to those versions. Two mechanisms described
here are being changed by Microsoft at the time of writing: the way an administrator's elevated
rights are held on Windows 11 (Section 5.6), and the protocol by which local accounts authenticate
across the network (Section 6.4). The text marks both, and the reader should consult the current
vendor documentation listed in Appendix D.
