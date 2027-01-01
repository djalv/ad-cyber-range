# Preface {#preface}

## Purpose of this text

A computer that remembers passwords is a convenience that few people would give up. It fills in a form, connects a drive
and opens a remote desktop, and nobody has to type. What it remembers lies somewhere, protected by something, for
somebody. Most people who use it, and many who administer it, could not say by what and for whom.

This text studies what Windows and its programs store, how it is protected, and what follows when the protection works
exactly as designed. It has two aims. The first is general: to explain the storage of credentials precisely enough that
the reader can say, for any stored entry, *whose it is, who can use it, whether it still works, and what it opens*. The
second is particular: to prepare the reader for **AD-08 Vault**, a scenario family of the AD Cyber Range, an engineering
platform that builds disposable, isolated Active Directory laboratories for authorized identity-security training.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and removed. It does **not** contain
the solution to the Vault exercise: it does not say which entry, identity or setting is at fault in the laboratory, it
gives no commands or tools for obtaining a stored secret, and it does not describe the path to the laboratory's target.

Every statement about the laboratory is drawn from material the platform publishes to students: the briefing, the
engagement contract, the public description of the family's topology and the roles that every family shares. The text
was written before the laboratory was built. It describes a design, not an observed run.

Examples outside the laboratory boxes use an invented orchestra, its invented staff and invented programs. They
illustrate a mechanism and hint at nothing.

## Intended reader and prerequisites

The text assumes the material of *Active Directory Fundamentals*, cited here as *Fundamentals*. In particular, the
reader should already be able to explain:

- what an access token is, and how it comes into being at a logon (*Fundamentals*, Section 5.6);
- what a service account and a managed service account are (*Fundamentals*, Chapter 12);
- the difference between an observation, a hypothesis and a proof (*Fundamentals*, Section 14.5).

Two other texts are close neighbors, and help without being required. *Local Administration in a Domain*, cited as
*Local Administration*, treats what a logon leaves on a computer and what its administrator can do. *Windows Services
and Local Privilege*, cited as *Services*, treats the boundary between an ordinary user and the system.

## Organization

The text is divided into four parts.

- **Part I, What a Computer Remembers** (Chapters 1 to 3), describes the profile of a user, the reasons for storing
  credentials with the places where Windows does it, and Credential Manager.
- **Part II, Protection by Identity** (Chapters 4 to 8), studies the Data Protection API, its chain of keys, the part
  that the domain plays, the programs that build on it, and what Credential Guard isolates.
- **Part III, Risk and Defense** (Chapters 9 to 12), explains what a stored credential exposes and to whom, how less is
  stored, which records exist, and how stored entries are reviewed and removed without stopping anybody's work.
- **Part IV, The Vault Laboratory** (Chapters 13 to 15), describes the laboratory's architecture, the sequence in which
  it is built and the engagement the student carries out in it.

A glossary, reference tables, the answers to the review questions and a list of primary sources close the text.

## How to read this text

The chapters build on one another and are intended to be read in order. Each opens with its learning objectives and
closes with a summary and a set of review questions, whose answers are in Appendix C. Attempt each question first.

`Monospaced text` denotes a literal value, and italic text marks a term where it is defined. The framed paragraphs are
those of *Fundamentals*.

## A note on versions

The Vault laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its workstations. The
principles of Part II have been stable for more than twenty years. The algorithms, the defaults of Credential Guard and
the methods of browsers have not. Where the text names such a detail, it says for which version, and the reader should
check it on the system at hand.
