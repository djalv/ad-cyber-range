# ADR 0054 — A third-party program comes once, by its digest

- **Status:** Accepted
- **Date:** 2027-01-01
- **Deciders:** Platform maintainer

## Context

AD-07 is about old programs that run as Windows services. Such a program does not know that it is a service: a wrapper
starts it and answers the Service Control Manager in its place. The study text says that a service of this family has
both parts and a configuration between them, so the lab needs a wrapper. Windows comes with none. Runs cannot reach the
Internet, and the repository holds no binary.

## Considered alternatives

- **A wrapper of our own, compiled on the server.** There would be no download. It would also be a program that no
  company has, with faults of its own, in the one place where the student looks.
- **`srvany`.** Many companies still have it. It belongs to a resource kit for Windows Server 2003 that Microsoft no longer
  offers, so nobody could fetch it from its source.
- **NSSM.** It is well known, and its last stable release is from 2014.
- **The file in the repository.** It would be at hand, and nobody can review a binary in a pull request.
- **WinSW, downloaded by the controller (chosen).** It has the MIT license and is maintained, and companies use it. Its
  configuration is a file beside the program, which is what the text describes.

## Decision

1. The role names one release by its address and its SHA-256 digest, as the images of `packer/` do. The digest is the one
   that GitHub publishes for the file, and it was compared with a download.
2. The controller downloads it once, into its cache (`~/.cache/adlab`), and copies it to the server. Ansible refuses a
   file with another digest.
3. It is used as it is, and it is not distributed: neither the repository nor a release of `adlab` contains it.
4. Only the program is used. Its command that installs a service is not: the role makes the service, so that its
   identity, its list and its path are where a reader of the repository finds them.
5. A new release is a change of address and digest, in a pull request that says what changed.

## Consequences

- (+) What the student examines is what they will meet elsewhere.
- (+) The supply chain is one line long, and a changed file stops the deployment.
- (−) The first deployment of AD-07 needs the controller to reach GitHub. Later ones do not, and neither do other
  families.
- (−) Nobody follows the releases automatically: Dependabot does not read the defaults of a role.
