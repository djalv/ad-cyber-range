# Preface {#preface}

## Purpose of this text

On every Windows computer, programs run that nobody started. They begin before anybody logs on, work through the night,
and often hold more rights than the person at the keyboard. They are called services. Most came with the system and are
well looked after. A few were installed by somebody, on some afternoon, according to instructions that have since been
lost.

This text studies what such a program is allowed to do, and above all *who decides what it does*. It has two aims. The
first is general: to explain services precisely enough that the reader can say, for any service, *as whom it runs, who
can change what it runs, and where the consequence of such a change ends*. The second is particular: to prepare the
reader for **AD-07 Legacy**, a scenario family of the AD Cyber Range, an engineering platform that builds disposable,
isolated Active Directory laboratories for authorized identity-security training.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and removed. It does **not** contain
the solution to the Legacy exercise: it does not say which service, permission or setting is at fault in the laboratory,
it gives no commands or tools for exploiting such a fault, and it does not describe the path to the laboratory's target.

Every statement about the laboratory is drawn from material the platform publishes to students: the briefing, the
engagement contract, the public description of the family's topology and the roles that every family shares. The text
was written before the laboratory was built. It describes a design, not an observed run.

Examples outside the laboratory boxes use an invented theatre, its invented staff and invented programs. They illustrate
a mechanism and hint at nothing.

## Intended reader and prerequisites

The text assumes the material of *Active Directory Fundamentals*, cited here as *Fundamentals*. In particular, the
reader should already be able to explain:

- what an access token and a security descriptor are (*Fundamentals*, Chapter 6, and Section 5.6);
- what a service account and a managed service account are (*Fundamentals*, Chapters 11 and 12);
- the difference between an observation, a hypothesis and a proof (*Fundamentals*, Chapter 14).

Two other texts are close neighbors, and help without being required. *Local Administration in a Domain*, cited as
*Local Administration*, treats local groups, elevation and what an administrator of one computer can do. *File Services
and Authorization*, cited as *File Services*, treats the permissions of files and folders and their inheritance.

## Organization

The text is divided into four parts.

- **Part I, Programs Without a Person** (Chapters 1 to 4), describes the Service Control Manager, the identities of
  services, their tokens, and what a process hands on to the processes it starts.
- **Part II, Who May Change a Service** (Chapters 5 to 7), studies the three places in which a service can be changed:
  the service itself, its files and its settings in the registry.
- **Part III, Risk and Defense** (Chapters 8 to 12), explains what a local boundary is and how it fails, how an old
  application gathers rights, which records a change leaves, and how services are reviewed and corrected without being
  stopped.
- **Part IV, The Legacy Laboratory** (Chapters 13 to 15), describes the laboratory's architecture, the sequence in which
  it is built and the engagement the student carries out in it.

A glossary, reference tables, the answers to the review questions and a list of primary sources close the text.

## How to read this text

The chapters build on one another and are intended to be read in order. Each opens with its learning objectives and
closes with a summary and a set of review questions, whose answers are in Appendix C. Attempt each question first.

`Monospaced text` denotes a literal value, and italic text marks a term where it is defined. The framed paragraphs are
those of *Fundamentals*.

## A note on versions

The Legacy laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its workstation. Unless a
statement is qualified, it applies to those versions. Services have changed little in many years. The permissions that
Windows puts on the drive and on new folders differ between versions and between servers and workstations, and what the
text says about them should be read again on the system at hand.
