# Preface {#preface}

## Purpose of this text

Somebody has to give a new password to the person who forgot theirs. If only the administrators of the domain could do
it, an organization would have either a long queue or too many administrators. Active Directory offers a third way: a
right over some objects, for some people, for one kind of change. The help desk receives it on a Tuesday, it works, and
nobody thinks of it again.

This text studies such rights: what exactly they allow, how far they reach, and how they come to allow more than the
work they were given for. It has two aims. The first is general: to explain the permissions of directory objects
precisely enough that the reader can say, for any object, *who can change it, how, and because of which entry*. The
second is particular: to prepare the reader for **AD-06 Locksmith**, the sixth scenario family of the AD Cyber Range, an
engineering platform that builds disposable, isolated Active Directory laboratories for authorized identity-security
training.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and removed. It does **not** contain
the solution to the Locksmith exercise: it does not say which object, group or right is at fault in the laboratory, it
gives no commands or tools for exploiting such a fault, and it does not describe the path to the laboratory's target.

Every statement about the laboratory is drawn from material the platform publishes to students: the briefing, the
engagement contract, the public description of the family's topology and the roles that every family shares. The text
was written before the laboratory was built. It describes a design, not an observed run.

Examples outside the laboratory boxes use an invented network of public libraries, its invented staff and invented
account names. They illustrate a mechanism and hint at nothing.

## Intended reader and prerequisites

The text assumes the material of *Active Directory Fundamentals*, cited here as *Fundamentals*. In particular, the
reader should already be able to explain:

- what an object, an attribute, a class and an organizational unit are (*Fundamentals*, Chapter 3);
- what a security identifier, a group and the access token are (*Fundamentals*, Chapter 5);
- what a security descriptor contains, and how an access check proceeds (*Fundamentals*, Chapter 6);
- the difference between an observation, a hypothesis and a proof (*Fundamentals*, Chapter 14).

*File Services and Authorization*, cited as *File Services*, treats the permissions of files in detail, and is the best
preparation for this text, since the mechanism is the same. It is not required: what a chapter needs from it is restated
in a sentence or two. Two other texts are mentioned in a few places, *Local Administration in a Domain*, cited as *Local
Administration*, and *Account Lifecycle and Password Policy*, cited as *Account Lifecycle*.

## Organization

The text is divided into four parts.

- **Part I, The Permissions of an Object** (Chapters 1 to 3), describes the descriptor that protects a directory object,
  the rights it can contain, and how a right is narrowed to one attribute or one operation.
- **Part II, How Rights Spread** (Chapters 4 to 7), studies inheritance between organizational units, the special
  protection of administrative accounts, what a right over an object is worth, and the design of a delegation.
- **Part III, Risk and Defense** (Chapters 8 to 11), explains how a delegation outgrows the work it was made for, how
  permissions are reviewed, which records a change leaves, and how rights are taken back without stopping those who need
  some of them.
- **Part IV, The Locksmith Laboratory** (Chapters 12 to 14), describes the laboratory's architecture, the sequence in
  which it is built and the engagement the student carries out in it.

A glossary, reference tables, the answers to the review questions and a list of primary sources close the text.

## How to read this text

The chapters build on one another and are intended to be read in order. Each opens with its learning objectives and
closes with a summary and a set of review questions, whose answers are in Appendix C. Attempt each question first.

`Monospaced text` denotes a literal value, and italic text marks a term where it is defined. The framed paragraphs are
those of *Fundamentals*.

## A note on versions

The Locksmith laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its workstation. Unless a
statement is qualified, it applies to those versions. The mechanism is as old as Active Directory. One part of it
changed after 2021, the rights of an object's owner (Section 1.4). A default that the text gives should be confirmed in
the current documentation (Appendix D), and on the system at hand.
