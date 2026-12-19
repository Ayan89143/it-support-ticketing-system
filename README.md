# Relay | IT support ticketing system

Relay is a single-user help desk demo built with Python, SQLite and a browser interface. A support agent can triage requests, record troubleshooting steps and check how a ticket changed over time. Ten fictional tickets load on first use.

## Dashboard Preview

<img width="1845" height="946" alt="image" src="https://github.com/user-attachments/assets/d5bf63e5-5c85-4854-8475-a2deb8a5a35c" />

## Run in GitHub Codespaces

1. Select **Code → Codespaces → Create codespace on main**.
2. Run the command below in the terminal. Python 3.10 or newer is recommended. No extra packages are needed.

```bash
python3 app.py
```

3. Open the forwarded **8000** link from the **Ports** tab. Keep it private. Leave the server running while you use the dashboard.
4. To stop the server, press **Ctrl+C** in the terminal. Stop the codespace separately when finished.

For a local demo, run the same command from this folder and visit [localhost:8000](http://localhost:8000). On Windows you can use `py app.py`. The interface needs the Python server to read and save tickets.

## Try a support case

Select **New ticket** and use these fictional details.

| Field | Example |
| --- | --- |
| Subject | Headset microphone silent in calls |
| Requested by | Robin Lane |
| Category | Hardware |
| Priority | High |
| Assigned to | Unassigned |
| Description | Audio plays through the headset, but colleagues cannot hear me. |

1. Create the ticket. Find it under **Unassigned**, then open it.
2. Set **Assigned to** to **Sam Ellis** and **Status** to **In progress**. Add a note such as “Checking which microphone the app is using.” Save the changes.
3. Open **My tickets**, find the ticket and set it to **Resolved**. Record the simulated fix, “Selected the headset microphone and confirmed audio in a test call.”
4. Refresh the page, search for “headset” and open the ticket again. The activity section should show the original request and both updates.

## How it works

- **All tickets** shows every request. **My tickets** uses the demo agent Sam Ellis. **Urgent** shows unresolved urgent requests. The four count cards filter by status within the current view.
- Search covers ticket numbers, subjects, descriptions, requesters, agents and categories. Use the priority dropdown or sort by update time or priority.
- Each save writes the ticket and its activity entry together in one SQLite transaction. A version number prevents two browser tabs from silently overwriting the same ticket.
- Tickets are stored in `relay-demo.sqlite3` in the current user's home directory. Restarting the server in the same environment retains data. Rebuilding or deleting a codespace can remove it.

## Project files

| File | Purpose |
| --- | --- |
| [app.py](app.py) | Python HTTP server, input validation, SQLite queries and sample data |
| [index.html](index.html) | Dashboard and ticket dialog |
| [style.css](style.css) | Layout, colour, typography and small-screen styles |
| [desk.js](desk.js) | Search, sorting, pagination, forms and requests to the server |
| [test_app.py](test_app.py) | Automated tests using temporary databases |

## Tests

```bash
python3 -m unittest -v
```

The tests cover creation, validation, reopening, reassignment, note history, database persistence, conflicting edits and HTTP responses. Several tests intentionally trigger error responses. Check the final test result.

## Scope

This is an AI-assisted learning project. The agent names are examples, with no login or user permissions. Use fictional data only. The Python development server is for private demonstrations and does not send email or connect to an organisation's systems.
