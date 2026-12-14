# rhea-peeyush-airport-transfers Specification

## Purpose
Specification for the Rhea & Peeyush Airport Transfers app.
## Requirements
### Requirement: Rhea Peeyush Module Existence
The system SHALL have a dedicated module named `rhea_peeyush_airport_transfers` to handle specific transportation bookings.

#### Scenario: Module setup
- **WHEN** the system is running
- **THEN** the `rhea_peeyush_airport_transfers` app SHALL be included in `INSTALLED_APPS`
- **AND** the app configuration SHALL use the name `rhea_peeyush_airport_transfers`.

### Requirement: Rhea Peeyush Sale Creation
The system SHALL accept transportation booking data via POST request to `/rhea-peeyush/buy/` and create a sale record.

#### Scenario: Successful sale creation
- **WHEN** a valid POST request is sent to `/rhea-peeyush/buy/` with booking data
- **THEN** the system SHALL create a new Sale record in the `rhea_peeyush_airport_transfers_sale` table
- **AND** the system SHALL return a Stripe payment link with `user` set to `rhea-peeyush`.

### Requirement: Server-side Price Recalculation
The system SHALL recompute the booking price on the server and SHALL ignore the price sent by the client. The total SHALL be the sum of the leg prices plus the hotel extra price per leg, where a leg costs nothing on a complimentary date and a valid VIP code makes the whole booking free.

#### Scenario: Complimentary dates
- **WHEN** a booking arrives on 2026-12-16 or 2026-12-17 and departs on 2026-12-20
- **THEN** the stored Sale price SHALL be 0 and no Stripe link SHALL be generated

#### Scenario: Charged alternative departure
- **WHEN** a booking departs on any date other than 2026-12-20
- **THEN** the stored Sale price SHALL be the departure leg price plus the hotel extra price per leg, regardless of the `price` sent in the request body
- **AND** the price sent to the Stripe service SHALL be that recomputed total

#### Scenario: Valid VIP code
- **WHEN** a booking carries a valid, enabled VIP code
- **THEN** the stored Sale price SHALL be 0 and no Stripe link SHALL be generated

### Requirement: Structured Booking Fields
The `/rhea-peeyush/buy/` endpoint SHALL accept `transport-type`, `hotel`, `passengers` and the per-leg `arriving-date`, `arriving-time`, `arriving-airline`, `arriving-flight`, `departing-date`, `departing-time`, `departing-airline` and `departing-flight` fields, and SHALL store them on the Sale. When they are absent (an older frontend), the system SHALL derive the transport type, dates, times and passenger count from the `stripe-data` description.

#### Scenario: Structured fields stored
- **WHEN** a valid booking includes the structured fields
- **THEN** the Sale SHALL store the transport type, hotel, passengers, and each active leg's date, time, airline and flight

#### Scenario: Missing required date
- **WHEN** the transport type includes a leg whose date is absent
- **THEN** the system SHALL return a JSON error and SHALL NOT create a Sale record


### Requirement: Rhea Peeyush Branding
The system SHALL use "Rhea & Peeyush" branding and updated confirmation email content.

#### Scenario: Confirmation email branding
- **WHEN** a confirmation email is sent for a Rhea Peeyush sale
- **THEN** the email subject SHALL be "Rhea & Peeyush Airport Transfer"
- **AND** the email template SHALL use the logo from `https://cancunconciergedmc.com/imgs/logo-v1.png`
- **AND** the email template SHALL contain the updated body text with the following message:
  "Dear Guest,
  Thank you very much for providing us your payment and the Cancun travel information. You will receive a detailed e-mail confirmation including arrival process at the airport and hotel departure time (for departure back to the airport) soon.
  Warm Regards. The Cancun Concierge DMC team."

#### Scenario: Index view message
- **WHEN** a GET request is made to `/rhea-peeyush/`
- **THEN** the system SHALL return a JSON response with `"message": "Rhea Peeyush App Running"`.

### Requirement: Rhea Peeyush Admin Integration
The system SHALL display the Rhea Peeyush sales in the admin sidebar.

#### Scenario: Admin sidebar presence
- **WHEN** an admin user logs in
- **THEN** the sidebar SHALL include a section for "Rhea Peeyush"
- **AND** it SHALL link to the Rhea Peeyush sale list.

