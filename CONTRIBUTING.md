# Contributing to DVA

Anyone may contribute: manufacturers, software vendors, shops, designers. You do not sign
anything separately. **Opening a pull request means you agree to the Contributor License
Agreement below**, which covers the specification under the
[Community Specification License 1.0](COMMUNITY-SPECIFICATION-LICENSE.md) and code under
`MIT OR Apache-2.0` (see [LICENSE.md](LICENSE.md)).

## How to contribute

- **Issues** are Discussion, Proposal (title starting `Proposal:`) or Spec Change, as the
  Contribution Policy below describes.
- **Code contributions**: sign off every commit (`git commit -s`). The sign-off records the
  source-code certification in the agreement below.
- **When a row layout changes**, change [docs/BINARY-LAYOUT.md](docs/BINARY-LAYOUT.md) and
  [tools/dva.py](tools/dva.py) in the same pull request, regenerate the fixtures
  (`python tools/fixtures.py`), and rerun `python tools/size_model.py` if sizes are quoted.
- **A new extension** starts as an issue titled `Proposal: extension <namespace>`, and then moves
  through the registry stages in [docs/CONFORMANCE.md](docs/CONFORMANCE.md).
- **Patents**: if you hold a patent that you believe a contribution touches, say so in the pull
  request. Exclusions are possible only within 45 days of a contribution, and are filed in
  [Notices.md](Notices.md) (licence Section 3).

---

## Contributor License Agreement

### Community Specification Contributor License Agreement 1.0

By making a Contribution to this repository, I agree to the terms of the following documents located at [https://github.com/CommunitySpecification/1.0](https://github.com/CommunitySpecification/1.0):

(a) Community Specification License 1.0 (01-community-specification-license-v1.md)

(b) Community Specification Governance Policy 1.0 (05-governance.md)

(c) Community Specification Contribution Policy 1.0 (06-contributing.md)

(d) Community Specification Code of Conduct (08-code-of-conduct.md)


In addition, for source code contributions, I certify that:

(a) The contribution was created in whole or in part by me and I have the right to submit it under the open source license indicated in the file; or (b) The contribution is based upon previous work that, to the best of my knowledge, is covered under an appropriate open source license and I have the right under that license to submit that work with modifications, whether created in whole or in part by me, under the same open source license (unless I am permitted to submit under a different license), as indicated in the file; or (c) The contribution was provided directly to me by some other person who certified (a), (b) or (c) and I have not modified it. (d) I understand and agree that this working group and the contribution may be public and that a record of the contribution (including all personal information I submit with it, including my sign-off) is maintained indefinitely and may be redistributed consistent with this agreement or the open source license(s) involved.

I represent that I am legally entitled to make the grants set forth in the documents above.  If my employer(s) has rights to intellectual property that may be infringed by the materials developed by this Working Group, I represent that I have received permission to enter these agreements on behalf of that employer.

---

## Contribution Policy

### Community Specification Contribution Policy 1.0

This document provides the contribution policy for specifications and other documents developed using the Community Specification process in a repository (each a “Working Group”).  Additional or alternate contribution policies may be adopted and documented by the Working Group.

## 1.	Contribution Guidelines.

This Working Group accepts contributions via pull requests. The following section outlines the process for merging contributions to the specification

**1.1.	Issues.**  Issues are used as the primary method for tracking anything to do with this specification Working Group.

**1.1.1.	Issue Types.**  There are three types of issues (each with their own corresponding label):

**1.1.1.1.	Discussion.** These are support or functionality inquiries that we want to have a record of for future reference. Depending on the discussion, these can turn into "Spec Change" issues.

**1.1.1.2.	Proposal.** Used for items that propose a new ideas or functionality that require a larger discussion. This allows for feedback from others before a specification change is actually written. All issues that are proposals should both have a label and an issue title of "Proposal: [the rest of the title]." A proposal can become a "Spec Change" and does not require a milestone.

**1.1.1.3.	Spec Change:** These track specific spec changes and ideas until they are complete. They can evolve from "Proposal" and "Discussion" items, or can be submitted individually depending on the size. Each spec change should be placed into a milestone.

## 2.	Issue Lifecycle.

The issue lifecycle is mainly driven by the Maintainer. All issue types follow the same general lifecycle. Differences are noted below.

**2.1.	Issue Creation.**

**2.2.	Triage.**

o	The Editor in charge of triaging will apply the proper labels for the issue. This includes labels for priority, type, and metadata.

o	(If needed) Clean up the title to succinctly and clearly state the issue. Also ensure that proposals are prefaced with "Proposal".

**2.3.	Discussion.**

o	"Spec Change" issues should be connected to the pull request that resolves it.

o	Whoever is working on a "Spec Change" issue should either assign the issue to themselves or make a comment in the issue saying that they are taking it.

o	"Proposal" and "Discussion" issues should stay open until resolved.

**2.4.	Issue Closure.**

## 3.	How to Contribute a Patch.

The Working Group uses pull requests to track changes. To submit a change to the specification:

**3.1	Fork the Repo, modify the Specification to Address the Issue.**

**3.2.	Submit a Pull Request.**

## 4.	Pull Request Workflow.

The next section contains more information on the workflow followed for Pull Requests.

**4.1.	Pull Request Creation.**

o	We welcome pull requests that are currently in progress. They are a great way to keep track of important work that is in-flight, but useful for others to see. If a pull request is a work in progress, it should be prefaced with "WIP: [title]". You should also add the wip label Once the pull request is ready for review, remove "WIP" from the title and label.

o	It is preferred, but not required, to have a pull request tied to a specific issue. There can be circumstances where if it is a quick fix then an issue might be overkill. The details provided in the pull request description would suffice in this case.

**4.2.	Triage**

o	The Editor in charge of triaging will apply the proper labels for the issue. This should include at least a size label, a milestone, and awaiting review once all labels are applied.

**4.3.	Reviewing/Discussion.**

o	All reviews will be completed using the review tool.

o	A "Comment" review should be used when there are questions about the spec that should be answered, but that don't involve spec changes. This type of review does not count as approval.

o	A "Changes Requested" review indicates that changes to the spec need to be made before they will be merged.

o	Reviewers should update labels as needed (such as needs rebase).

o	When a review is approved, the reviewer should add LGTM as a comment.

o	Final approval is required by a designated Editor. Merging is blocked without this final approval. Editors will factor reviews from all other reviewers into their approval process.

**4.4.	Responsive.** Pull request owner should try to be responsive to comments by answering questions or changing text. Once all comments have been addressed, the pull request is ready to be merged.

**4.5.	Merge or Close.**

o	A pull request should stay open until a Maintainer has marked the pull request as approved.

o	Pull requests can be closed by the author without merging.

o	Pull requests may be closed by a Maintainer if the decision is made that it is not going to be merged.
