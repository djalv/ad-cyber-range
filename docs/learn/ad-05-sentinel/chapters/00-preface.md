# Preface {#preface}

## Purpose of this text

An account is made for a person, on a day when somebody is waiting for it. The person then changes jobs, goes on leave,
or goes away for good, and nobody is waiting for the account any longer. It stays. After some years a directory holds
two populations, the people who work in the organization and the accounts that can log on, and the two are no longer
the same.

This text studies the distance between them, and the rules that stand between an account and somebody who guesses its
password. It has two aims. The first is general: to explain the life of an account, its states, and the password and
lockout policies precisely enough that the reader can say, for any account, whom it serves, whether it can be used
today, and *which rule protects it*. The second is particular: to prepare the reader for **AD-05 Sentinel**, the fifth
scenario family of the AD Cyber Range, an engineering platform that builds disposable, isolated Active Directory
laboratories for authorized identity-security training.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and removed. It does **not** contain
the solution to the Sentinel exercise: it does not say which account, attribute or policy is at fault in the laboratory,
it gives no commands or tools for exploiting such a fault, and it does not describe the path to the laboratory's target.

Every statement about the laboratory is drawn from material the platform publishes to students: the briefing, the
engagement contract, the public description of the family's topology and the roles that every family shares. The text
was written before the laboratory was built. It describes a design, not an observed run.

Examples outside the laboratory boxes use an invented printing company, its invented staff and invented account names.
They illustrate a mechanism and hint at nothing.

## Intended reader and prerequisites

The text assumes the material of *Active Directory Fundamentals*, cited here as *Fundamentals*. In particular, the
reader should already be able to explain:

- what a directory object and its attributes are (*Fundamentals*, Chapter 3);
- what a user account, a group and the access token are (*Fundamentals*, Chapter 5);
- how Group Policy is linked and processed, and what the domain password policy contains (*Fundamentals*, Chapter 7);
- the exchanges by which Kerberos issues tickets, and the events they leave (*Fundamentals*, Chapter 9);
- the difference between an observation, a hypothesis and a proof (*Fundamentals*, Chapter 14).

Two later texts are mentioned in a few places: *Local Administration in a Domain*, cited as *Local Administration*, for
the accounts that a computer keeps for itself, and *File Services and Authorization*, cited as *File Services*, for the
review of access. Neither is required.

*Fundamentals* introduced the password policy in a few pages. This text begins where those pages end. What a chapter
needs from them is restated in a sentence or two, not taught again.

## Organization

The text is divided into four parts.

- **Part I, The Life of an Account** (Chapters 1 to 3), describes why accounts are made, changed and closed, the states
  an account can be in, and what the directory remembers about its use.
- **Part II, The Rules** (Chapters 4 to 7), studies the scope of a rule in the directory, the password policy of the
  domain, the lockout of accounts, and the fine-grained policies that replace both for some accounts.
- **Part III, Risk and Defense** (Chapters 8 to 12), explains what an account without an owner is worth to an intruder,
  what lockout prevents and what it does not, which records a failed logon leaves, how accounts are reviewed, and how
  they are closed without stopping anybody's work.
- **Part IV, The Sentinel Laboratory** (Chapters 13 to 15), describes the laboratory's architecture, the sequence in
  which it is built and the engagement the student carries out in it.

A glossary, reference tables, the answers to the review questions and a list of primary sources close the text.

## How to read this text

The chapters build on one another and are intended to be read in order. Each opens with its learning objectives and
closes with a summary and a set of review questions, whose answers are in Appendix C. Attempt each question before
consulting the answer.

`Monospaced text` denotes a literal value, and italic text marks a term where it is defined. The framed paragraphs are
those of *Fundamentals*: definitions, key points, notes on where a concept appears in the laboratory, and cautions about
frequent errors.

## A note on versions

The Sentinel laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its workstation. Unless a
statement is qualified, it applies to those versions. The mechanisms of this text are old and stable. The advice about
them is not: what was recommended about the expiration of passwords for twenty years is no longer recommended (Section
5.5). Where the text gives a default or a recommendation, the reader should confirm it in the current documentation
listed in Appendix D.
