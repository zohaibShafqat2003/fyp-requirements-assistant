## UI Pro Max Search Results
**Domain:** ux | **Query:** layout sidebar panel wizard split-screen
**Source:** ux-guidelines.csv | **Found:** 3 results

### Result 1
- **Category:** Layout
- **Issue:** Content Jumping
- **Platform:** Web
- **Description:** Layout shift when content loads is jarring
- **Do:** Reserve space for async content
- **Don't:** Let images/content push layout around
- **Code Example Good:** aspect-ratio or fixed height
- **Code Example Bad:** No dimensions on images
- **Severity:** High

### Result 2
- **Category:** Responsive
- **Issue:** Breakpoint Testing
- **Platform:** Web
- **Description:** Test at all common screen sizes
- **Do:** Test at 320 375 414 768 1024 1440
- **Don't:** Only test on your device
- **Code Example Good:** Multiple device testing
- **Code Example Bad:** Single device development
- **Severity:** Medium

### Result 3
- **Category:** Accessibility
- **Issue:** Heading Hierarchy
- **Platform:** Web
- **Description:** Screen readers use headings for navigation
- **Do:** Use sequential heading levels h1-h6
- **Don't:** Skip heading levels or misuse for styling
- **Code Example Good:** h1 then h2 then h3
- **Code Example Bad:** h1 then h4
- **Severity:** Medium

