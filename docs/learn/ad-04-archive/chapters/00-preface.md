# Preface {#preface}

## Purpose of this text

Most of what an organization knows is in files. The directory decides who a person is, and a file server decides what
that person may read. The second decision is made by thousands of small lists, written over many years by different
people, and it is rare that anybody can say what all of them allow when they are taken together.

This text studies that second decision. It has two aims. The first is general: to explain shares, permissions,
inheritance and groups precisely enough that the reader can say, for any person and any document, whether that person
can read it, and *which entry in which list* decides it. The second is particular: to prepare the reader for **AD-04
Archive**, the fourth scenario family of the AD Cyber Range, an engineering platform that builds disposable, isolated
Active Directory laboratories for authorized identity-security training.

## What this text does not contain

The text explains how a class of weakness arises and how it is prevented, detected and removed. It does **not** contain
the solution to the Archive exercise: it does not say which folder, group or permission is at fault in the laboratory,
it gives no commands or tools for exploiting such a fault, and it does not describe the path to the laboratory's target
document.

Every statement about the laboratory is drawn from material the platform publishes to students: the briefing, the
engagement contract, the public description of the family's topology and the roles that every family shares. The text
was written before the laboratory was built. It describes a design, not an observed run.

Examples outside the laboratory boxes use an invented server, `srv-f`, and invented departments, groups and people. They
illustrate a mechanism and hint at nothing.

## Intended reader and prerequisites

The text assumes the material of two earlier study texts of the platform: *Active Directory Fundamentals*, cited here as
*Fundamentals*, and, for a few sections, *Local Administration in a Domain*, cited as *Local Administration*. In
particular, the reader should already be able to explain:

- the difference between authentication and authorization (*Fundamentals*, Chapter 1);
- security identifiers, groups and the access token (*Fundamentals*, Chapter 5);
- the parts of a security descriptor and the purpose of a system access control list (*Fundamentals*, Chapter 6);
- the difference between an observation, a hypothesis and a proof (*Fundamentals*, Chapter 14).

*Fundamentals* introduced file permissions in a single chapter, as much as the first laboratory needed. This text begins
where that chapter ends. What a chapter needs from it is restated in a sentence or two, not taught again.

## Organization

The text is divided into four parts.

- **Part I, The File Server** (Chapters 1 to 3), describes how a folder is offered to the network, what the lists
  attached to a file contain, and how they pass from a folder to what is inside it.
- **Part II, Effective Access** (Chapters 4 to 6), joins the lists. It follows the decision made when a file is opened,
  adds the permissions of the share, and studies the groups through which people receive almost every right they have.
- **Part III, Risk and Defense** (Chapters 7 to 10), explains how the access people have drifts away from the access
  that was planned, how a review finds the distance, which records an access leaves, and how a correction is made and
  tested without stopping anybody's work.
- **Part IV, The Archive Laboratory** (Chapters 11 to 13), describes the laboratory's architecture, the sequence in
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

The Archive laboratory runs Windows Server 2022 on its servers and Windows 11 Enterprise on its workstation. Unless a
statement is qualified, it applies to those versions. Access control on files has changed little in twenty years. The
protocol that carries files across the network has not stood still: recent versions of Windows require its messages to
be signed, and earlier ones did not (Section 1.6). The reader should consult the current vendor documentation listed in
Appendix D.
