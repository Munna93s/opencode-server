---
name: car-mechanics
description: >
  Use for car repair and diagnostics: OBD-II codes, engine/drive/brake faults, scheduled maintenance, and common repair procedures. Trigger: check engine light, misfire, brake pulsation, car noise, service interval.
user-invokable: true
metadata:
  author: SkillDB
  source: https://skilldb.dev/skills/automotive-skills/car-mechanics
  pack: automotive-skills
  installed: "2026-11-28"
---

# Car Mechanics

## Core Philosophy

Modern automotive repair is fundamentally a diagnostic discipline. The days of swapping parts until something works are over. A competent mechanic begins with the customer's description of symptoms, correlates that with visual inspection and scan tool data, and narrows the fault to a specific system before ever picking up a wrench. This systematic approach saves time, money, and the frustration of misdiagnosis.

Understanding how vehicle systems interact is more important than memorizing torque specs. A misfire code might point to ignition, fuel delivery, compression, or even a network communication fault. The mechanic who understands the relationship between the ECU, sensors, actuators, and mechanical components will find the root cause far faster than one who treats each code as an isolated event.

Preventive maintenance remains the single most cost-effective strategy for vehicle longevity. Oil changes, coolant flushes, timing belt replacements, and brake inspections performed on schedule prevent cascading failures that turn a fifty-dollar service into a four-thousand-dollar repair. Every maintenance interval exists because engineers determined the statistical failure point of a component under normal use.

## Key Techniques

### Systematic Diagnostics with OBD-II

Start every diagnostic session by connecting a scan tool and reading both stored and pending codes. Record freeze frame data, which captures the exact operating conditions when the fault occurred. Cross-reference codes with known Technical Service Bulletins for the specific make, model, and year. Use live data streaming to monitor sensor readings in real time while replicating the customer's complaint. Compare actual values against manufacturer specifications. For example, a MAP sensor reading that does not change with throttle input points to a wiring or sensor fault, while one that reads correctly at idle but goes erratic under load suggests an intermittent connection or vacuum leak.

### Engine Mechanical Assessment

Compression testing and leak-down testing reveal the mechanical health of the engine without disassembly. A compression test identifies which cylinders are weak; a leak-down test tells you where the pressure is escaping: past the rings, through the head gasket, or out a valve. When performing a compression test, disable the ignition and fuel systems, remove all spark plugs, and crank the engine through at least four compression strokes per cylinder. Record both the peak value and the number of strokes to reach it. A cylinder that builds pressure slowly likely has ring wear, while one that never builds adequate pressure may have a valve seating issue.

### Brake System Service and Diagnosis

Brake diagnosis begins with a road test to identify symptoms: pulling, pulsation, noise, or soft pedal feel. Pulling suggests uneven caliper application or contaminated pads. Pulsation indicates rotor thickness variation, which is measured with a micrometer at multiple points around the rotor. Soft pedal feel warrants immediate inspection of fluid level, master cylinder function, and a check for leaks at every caliper, hose, and line. When replacing pads, always measure rotor thickness against the discard specification, inspect caliper slides for binding, and verify even pad wear side to side. Uneven wear across an axle points to a seized caliper slide pin or piston.

## Best Practices

*   Always torque fasteners to manufacturer specifications using a calibrated torque wrench rather than relying on feel or impact gun settings
*   Replace seals, gaskets, and one-time-use fasteners whenever a component is removed, even if the old ones appear intact
*   Document every diagnostic step, measurement, and finding so the repair path is traceable and defensible
*   Road test before and after every repair to confirm the complaint is resolved and no new symptoms have been introduced
*   Keep scan tool software updated to ensure coverage for the latest model years and expanded parameter IDs
*   Use factory service information as the primary reference and treat aftermarket repair databases as supplementary
*   Wear appropriate PPE including safety glasses, nitrile gloves, and hearing protection when using air tools

## Anti-Patterns

*   **Parts cannon approach**: Replacing components one at a time without diagnostic confirmation wastes money, time, and customer trust, and often leaves the actual fault unresolved.
*   **Ignoring related systems**: Replacing an oxygen sensor without checking for exhaust leaks, fuel trim issues, or catalytic converter efficiency misses the upstream cause and guarantees a return visit.
*   **Skipping calibration and relearn procedures**: Many modern components such as throttle bodies, TPMS sensors, and crankshaft position sensors require a relearn or calibration procedure after replacement that, if skipped, causes driveability issues or warning lights.
*   **Reusing contaminated fluids**: Brake fluid that has absorbed moisture, coolant that has lost its pH buffering, or transmission fluid that has darkened and developed a burnt smell must be replaced, never topped off and put back into service.
*   **Overlooking maintenance history**: Jumping to complex diagnoses without first checking whether basic maintenance is current leads to wasted diagnostic time when the root cause is simply a clogged air filter or degraded spark plugs.
