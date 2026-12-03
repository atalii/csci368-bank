# CSCI 368 Project

please don't hack me :(

## Development/Hacking

Run `pip install --editable .` (preferably in a venv); the commands `bank` and
`atm` will now be available to run at the command line with the CLI options as
specified per the assignment.

## Violating the (Spirit of the) Spec

Account names are stored, but never read. Keys identify accounts uniquely. Also, on principle, I don't enforce any limitations on the file path in excess of what the filesystem itself does.
