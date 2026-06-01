# Feature Specification: Appointment Scheduler Backend Service

**Feature Branch**: `001-appointment-scheduler`

**Created**: 2026-06-01

**Status**: Draft

**Input**: User description: "Build a backend service for an Appointment Scheduler application to replace manual booking systems. Core requirements: (1) Resource Constrained Booking — allow a user to request a service appointment for a specific vehicle, service type, and dealership at a desired time. (2) Real-Time Availability Check — before confirming, check for the availability of both a ServiceBay and a qualified Technician for the entire service duration. (3) Confirmed Appointment Record — upon success, create a persistent Appointment record associating the customer, vehicle, technician, and service bay."

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Book a Service Appointment (Priority: P1)

A customer submits a request to book a service appointment at a specific dealership for a specific vehicle and service type at a desired date and time. The system simultaneously checks whether a ServiceBay and a qualified Technician are both free for the entire duration of the service. If both are available, the system atomically reserves them and returns a confirmed appointment record. If either is unavailable, the system rejects the request with a clear reason.

**Why this priority**: This is the single core capability of the service. Every other feature depends on this working correctly. It delivers the primary business value — replacing the manual booking process.

**Independent Test**: Can be fully tested by submitting a booking request via the API and verifying that a confirmed appointment record is created (or a structured rejection is returned), with no double-bookings occurring even under concurrent load.

**Acceptance Scenarios**:

1. **Given** a customer has a vehicle registered, a dealership has at least one ServiceBay free and one qualified Technician free for the requested time window, **When** the customer submits a booking request with valid vehicle ID, service type, dealership ID, and desired start time, **Then** the system returns a confirmed Appointment record with assigned ServiceBay, Technician, calculated end time, and a unique Appointment ID.

2. **Given** all ServiceBays at the requested dealership are occupied during the requested time window, **When** the customer submits a booking request, **Then** the system rejects the request with a response indicating no ServiceBay is available and does not create an Appointment record.

3. **Given** no Technician at the requested dealership is both qualified for the service type and free during the requested time window, **When** the customer submits a booking request, **Then** the system rejects the request with a response indicating no qualified Technician is available and does not create an Appointment record.

4. **Given** two customers simultaneously request the last available ServiceBay + Technician slot, **When** both requests arrive concurrently, **Then** exactly one request succeeds with a confirmed Appointment and the other receives a rejection — no double-booking occurs.

---

### User Story 2 - Receive Structured Rejection with Reason (Priority: P2)

A customer submits a booking request that cannot be fulfilled. The system returns a structured, human-readable rejection that clearly communicates whether the failure was due to no available ServiceBay, no qualified Technician, both being unavailable, or an invalid request (e.g., past time, unknown dealership/service type).

**Why this priority**: Customers and upstream systems need actionable feedback when booking fails. Without clear rejection reasons, the service cannot drive self-service recovery (e.g., "try a different time" vs. "this dealership does not offer that service type").

**Independent Test**: Can be tested independently by submitting booking requests that are designed to fail each rejection reason category and asserting the structured error response matches the expected reason code and message.

**Acceptance Scenarios**:

1. **Given** a booking request references a service type not offered at the specified dealership (no qualified technicians exist), **When** the request is submitted, **Then** the response contains a rejection reason code of `NO_QUALIFIED_TECHNICIAN` and a descriptive message.

2. **Given** a booking request specifies a desired start time in the past, **When** the request is submitted, **Then** the response contains a rejection reason code of `INVALID_REQUESTED_TIME` and a descriptive message.

3. **Given** a valid request where ServiceBay is available but no qualified Technician is free, **When** the request is submitted, **Then** the rejection reason code is `NO_AVAILABLE_TECHNICIAN` (available at dealership but not at that time), distinct from `NO_QUALIFIED_TECHNICIAN`.

---

### User Story 3 - Retrieve a Confirmed Appointment (Priority: P3)

After a successful booking, an upstream system or customer-facing layer can retrieve the full details of a confirmed Appointment by its unique ID, including the assigned resources and time window.

**Why this priority**: Confirmations must be retrievable to support downstream workflows such as customer notifications, reminders, and dealership scheduling displays. This is a supporting capability rather than the core booking logic.

**Independent Test**: Can be tested independently by creating a confirmed appointment via the booking API, then fetching it by ID and asserting all fields (customer ID, vehicle ID, service type, service bay, technician, start time, end time) are correctly persisted and returned.

**Acceptance Scenarios**:

1. **Given** a confirmed Appointment exists, **When** a retrieval request is made with the Appointment ID by the owning customer, **Then** the system returns the full Appointment record including all associated entity IDs and the confirmed time window.

2. **Given** no Appointment exists for the provided ID, **When** a retrieval request is made, **Then** the system returns a not-found response with an appropriate error code.

3. **Given** a confirmed Appointment exists belonging to Customer A, **When** Customer B submits a retrieval request using that Appointment ID, **Then** the system returns a not-found response (identical to scenario 2) — the existence of the Appointment is not revealed to Customer B.

---

### Edge Cases

- What happens when the requested time is in the past? → Rejected with `INVALID_REQUESTED_TIME`.
- What happens when the service duration for the requested service type would extend beyond the end of a valid booking window? → Rejected with `INSUFFICIENT_AVAILABILITY_WINDOW`.
- What happens when the dealership ID or service type ID does not exist in the system? → Rejected with `RESOURCE_NOT_FOUND`.
- What happens when two concurrent requests target the same last available slot? → Exactly one succeeds; the other receives a rejection. No phantom confirmations or silent overwrites.
- What happens when a ServiceBay exists but no Technician at that dealership is qualified for the service type at all (not just busy)? → Rejected with `NO_QUALIFIED_TECHNICIAN`, distinct from a temporarily-busy technician.
- What happens if the customer provides a vehicle ID that does not exist, or that belongs to a different customer? → Both cases are rejected with `RESOURCE_NOT_FOUND`; the system does not distinguish between the two to avoid disclosing vehicle ID validity.

---

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST allow a caller to request an appointment by providing a customer ID, vehicle ID, service type ID, dealership ID, and desired start date/time.
- **FR-002**: System MUST determine the required service duration from the service type definition and calculate the required time window (start time → start time + duration).
- **FR-003**: System MUST check, in real time, whether at least one ServiceBay at the requested dealership is available for the entire calculated time window before confirming a booking.
- **FR-004**: System MUST check, in real time, whether at least one Technician at the requested dealership is both qualified for the requested service type and available for the entire calculated time window before confirming a booking.
- **FR-005**: System MUST perform the availability check and reservation atomically — no two concurrent booking requests must be able to claim the same ServiceBay or Technician slot simultaneously.
- **FR-006**: System MUST create and persist a confirmed Appointment record when both a ServiceBay and a qualified Technician are available, associating the customer ID, vehicle ID, service type ID, assigned ServiceBay ID, assigned Technician ID, confirmed start time, and calculated end time.
- **FR-007**: System MUST reject a booking request and return a structured error response (with a machine-readable reason code and a human-readable message) when availability conditions are not met.
- **FR-008**: System MUST reject a booking request when the desired start time is in the past.
- **FR-009**: System MUST reject a booking request when the provided dealership ID, service type ID, or vehicle ID does not correspond to a resource that is visible to the requesting customer. A vehicle ID that exists in the system but belongs to a different customer MUST be treated identically to a non-existent vehicle and return `RESOURCE_NOT_FOUND` — the existence of the vehicle must not be disclosed.
- **FR-010**: System MUST allow retrieval of a confirmed Appointment record by its unique Appointment ID.
- **FR-011**: System MUST ensure that no ServiceBay or Technician is double-booked across all confirmed Appointments at any point in time.
- **FR-012**: System MUST enforce customer data isolation — a customer may only retrieve Appointment records associated with their own `customer_id`. A retrieval request for an Appointment belonging to a different customer MUST return the same `404 RESOURCE_NOT_FOUND` response as a non-existent Appointment (the existence of the record must not be disclosed).

### Key Entities

- **Customer**: The person requesting the appointment. Identified by a unique customer ID. Identity and authentication are managed externally; the service receives a pre-verified customer ID.
- **Vehicle**: The customer's vehicle being serviced. Associated with a customer. Has a unique vehicle ID.
- **Dealership**: The physical location where services are performed. Contains a set of ServiceBays and employs Technicians.
- **ServiceType**: A category of automotive service (e.g., oil change, brake inspection). Has a predefined duration (in minutes). Qualification is binary — a Technician is either qualified or not qualified for a given ServiceType; there are no skill tiers or levels in v1.
- **ServiceBay**: A physical workspace within a Dealership where a vehicle is serviced. Can be occupied by at most one Appointment at any given time.
- **Technician**: A staff member at a Dealership who is qualified to perform one or more ServiceTypes. Qualification per ServiceType is a flat yes/no record (no tiers). Can be assigned to at most one Appointment at any given time.
- **Appointment**: A confirmed booking record. Links a Customer, Vehicle, ServiceType, ServiceBay, and Technician to a specific confirmed start time and calculated end time at a Dealership.

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A booking request (confirmed or rejected) completes in under 1 second at p95 under normal operating load.
- **SC-002**: When N requests simultaneously compete for exactly 1 available slot, exactly 1 request succeeds with a confirmed Appointment and exactly N−1 requests receive a structured rejection — for any N from 2 to 500. Zero double-bookings are produced in any such scenario.
- **SC-003**: The service produces zero double-bookings and zero data corruption when 500 simultaneous in-flight HTTP requests are made to `POST /api/v1/appointments` competing for the same resource slots — verified by a concurrency correctness test.
- **SC-004**: 100% of rejected booking requests include a structured error response with a machine-readable reason code.
- **SC-005**: Appointment retrieval by ID completes in under 200 ms at p95.
- **SC-006**: Replacing the manual booking process reduces appointment scheduling time from minutes to under 1 second as measured by end-to-end booking request latency.

---

## Assumptions

## Clarifications

### Session 2026-06-01

- Q: Should customer data isolation (a customer cannot retrieve another customer's appointment by guessing an ID) be an explicit functional requirement? → A: Yes — add FR-012: retrieval enforces customer ownership; cross-customer access returns `404 RESOURCE_NOT_FOUND` (not 403) to avoid confirming record existence.
- Q: What should happen when an authenticated customer submits a booking request using a vehicle ID that exists but belongs to a different customer? → A: Reject with `RESOURCE_NOT_FOUND` — identical response to a non-existent vehicle; existence of the vehicle must not be disclosed (FR-009 updated).
- Q: Does Technician qualification for a ServiceType have skill tiers or levels? → A: No — flat yes/no only in v1; a Technician is either qualified or not qualified for a ServiceType. ServiceType entity description updated.
- Q: What does "500 concurrent booking requests" in SC-003 mean precisely — simultaneous in-flight requests or requests per second? → A: 500 simultaneous in-flight HTTP requests to `POST /appointments`; this is a correctness criterion (no double-booking), not a throughput benchmark. SC-003 updated.
- Q: What is the precise pass/fail definition for the "no double-booking" correctness test in SC-002? → A: When N simultaneous requests compete for exactly 1 slot, exactly 1 succeeds (CONFIRMED) and exactly N−1 are rejected — for any N from 2 to 500. SC-002 updated.

---

## Assumptions

- Service duration is predefined per ServiceType and stored in the system; the service does not calculate or estimate durations dynamically.
- Each Dealership's set of ServiceBays and Technicians, along with Technician qualification data, is already maintained in the system as reference data; this service reads but does not manage that data.
- Authentication and customer identity verification are handled by an upstream gateway; this service receives a pre-verified customer ID and does not perform authentication itself.
- A Technician can only be assigned to one Appointment at a time (no parallel assignments).
- A ServiceBay can only host one Appointment at a time.
- Business hours and dealership operating schedules are out of scope for v1; the service does not enforce time-of-day or day-of-week restrictions.
- Appointment cancellation, rescheduling, and waitlisting are out of scope for v1.
- Multi-vehicle appointments (a single appointment for more than one vehicle) are out of scope for v1.
- Payment processing is out of scope for this service.
- The service is a backend API; there is no user-facing UI in scope.
