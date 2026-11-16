# Business pilot acceptance checklist

The included demo and automated browser tests support local review. Business acceptance requires actual representative users; it is not marked complete by automated checks.

## Administrator and owner

- Deploy to staging, verify HTTPS, secrets, readiness, private storage and backup/restore.
- Create the real organisation, enable owner MFA, invite a staff operator/instructor and a member.
- Configure platform URLs, email and approved price hosts through Settings & connections. Verify actual SMTP delivery and one authorised source refresh.
- Confirm that the member cannot access other users' requests or another organisation's records.
- Suspend a pilot member and verify existing sessions immediately lose workspace access.

## Service request journey

1. Member submits a drone, research, institutional or Telegenic request.
2. Operator reviews it, records the correct service brief, and schedules assigned milestones.
3. Operator issues a quotation and then a revision. Member sees both versions and can accept only the current one.
4. Operator starts work, completes milestones, uploads a private file and submits it for approval.
5. Member requests changes; operator uploads and submits a replacement version; member accepts it.
6. Request can close only when milestones are complete and current deliverables have approval. Notifications, audit entries and the export show the expected records.

## Academy journey

1. Manager creates a draft course and assigns a staff instructor.
2. Instructor edits only that course, adds lessons, resource links, private material and assessment questions, then publishes it.
3. Member enrols, accesses materials, completes lessons and passes the assessment.
4. Learner report shows lesson progress and assessment results. One certificate is issued.
5. Member shares its signed verification link; it verifies. Manager revokes the certificate and the same link shows revocation.

## Community and classroom

- Member joins a study group, posts a discussion, shares a private resource and leaves. Access is withdrawn after leaving.
- Manager hides a discussion post and confirms it disappears for members.
- Two users compete for the last classroom seat; only one reservation succeeds.
- A user attempts overlapping reservations and receives the correct rejection.
- Staff records attendance; manager cancels a session; reservation holders receive notifications.

Record the named reviewer, date, observed results and unresolved issues for each journey. Do not substitute sample prices or mock delivery for verification of a live integration.
