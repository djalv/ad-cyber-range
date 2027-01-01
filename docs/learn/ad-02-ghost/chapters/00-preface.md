# Preface {#preface}

## Purpose of this text

Somebody asks a domain controller for a ticket in the name of a colleague. Should the domain controller answer? For most
accounts it first wants to see a proof that the one who asks knows the password. For a few it does not. The setting is
one check box among a dozen. It was ticked years ago for a program that no longer exists, and since then the domain has
given an answer to everybody who asked.

This text studies that first exchange: what is asked, what is proven, what the answer contains, and what follows when
the proof is left out. It has two aims. The first is general: to explain Kerberos pre-authentication precisely enough
that the reader can say, for any account, *who receives an answer, what it is worth, and under which conditions it
becomes a danger*. The second is particular: to prepare the reader for **AD-02 Ghost**, a scenario family of the AD
Cyber Range, an engineering platform that builds disposable, isolated Active Directory laboratories for authorized
identity-security training.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and removed. It does **not** contain
the solution to the Ghost exercise: it does not say which account or setting is at fault in the laboratory, it gives no
commands or tools for exploiting such a fault, and it does not describe the path to the laboratory's target.

Every statement about the laboratory is drawn from material the platform publishes to students: the briefing, the
engagement contract, the public description of the family's topology and the roles that every family shares. The text
was written before the laboratory was built. It describes a design, not an observed run.

Examples outside the laboratory boxes use an invented botanical garden, its invented staff and invented account names.
They illustrate a mechanism and hint at nothing.

## Intended reader and prerequisites

The text assumes the material of *Active Directory Fundamentals*, cited here as *Fundamentals*. In particular, the
reader should already be able to explain:

- what a principal, a ticket, a session key and the Key Distribution Center are (*Fundamentals*, Chapter 9);
- how a service ticket can expose the password of a service account (*Fundamentals*, Chapter 13);
- what a managed service account is (*Fundamentals*, Chapter 12);
- the difference between an observation, a hypothesis and a proof (*Fundamentals*, Chapter 14).

Two later texts are close neighbors, and help without being required. *Account Lifecycle and Password Policy*, cited as
*Account Lifecycle*, treats the states of accounts and the limits of lockout. *Directory Permissions and Delegated
Administration*, cited as *Directory Permissions*, explains who can read and change the attributes of an account.

## Organization

The text is divided into four parts.

- **Part I, Proof Before the Answer** (Chapters 1 to 4), describes the first exchange of Kerberos message by message,
  the way from a password to a key, and what the proof does and does not prove.
- **Part II, Exceptions** (Chapters 5 and 6), studies the setting that excuses an account from the proof, and the
  reasons for which such settings are made and forgotten.
- **Part III, Risk and Defense** (Chapters 7 to 10), explains what a missing proof exposes, which records it leaves, how
  exceptions are reviewed, and how they are ended without stopping those who still need them.
- **Part IV, The Ghost Laboratory** (Chapters 11 to 13), describes the laboratory's architecture, the sequence in which
  it is built and the engagement the student carries out in it.

A glossary, reference tables, the answers to the review questions and a list of primary sources close the text.

## How to read this text

The chapters build on one another and are intended to be read in order. Each opens with its learning objectives and
closes with a summary and a set of review questions, whose answers are in Appendix C. Attempt each question first.

`Monospaced text` denotes a literal value, and italic text marks a term where it is defined. The framed paragraphs are
those of *Fundamentals*.

## A note on versions

The Ghost laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its workstation. Unless a
statement is qualified, it applies to those versions. Pre-authentication itself is old and stable. The encryption types
around it are not: Microsoft has been withdrawing RC4 from Kerberos in steps, and the state of a given domain depends on
its versions and updates (Section 3.5). What the text says about encryption types should be confirmed on the system at
hand.
