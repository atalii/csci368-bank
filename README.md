# CSCI 368 Project

please don't hack me :(

## Development/Hacking

Run `pip install --editable .` (preferably in a venv); the commands `bank` and
`atm` will now be available to run at the command line with the CLI options as
specified per the assignment.

Note that the automated tests (run with `pytest`) don't work.

## Violating the (Spirit of the) Spec

Account names are stored, but never read. Keys identify accounts uniquely. Also, on principle, I don't enforce any limitations on the file path in excess of what the filesystem itself does, nor do I enforce any limitations on the host addresses.

## Design

The bank program runs an ephemeral CA and, using this CA, generates a certificate for the TLS server it also runs. It distributes the public keys of the CA as well as a private key and cert and to the ATM program. Users are given TLS certificates signed by the same CA. They authenticate with this certificate when connecting to the bank and identify themselves with the serial number of their certificate. (As noted above, this makes account names decorative; they exist only to meet the logging specification.)

At the layer above TLS, the client (ATM) sends an RPC call as a JSON object to the server, and the server responds. The connection is then terminated. This JSON object has an additional "padding" entry of random length to prevent an eavesdropper from being able to detect the kind of payload. (Grace suggested to me that the stream cipher in TLS will already do this, but I'm not confident enough to rely on this.) All of this implementation is standard, modulo the RPC protocol. I'd have used protobufs if I felt that such an external library would be allowed, since this would provide codegen obviating most of the assignment. Instead, I implemented a reflection-based RPC layer such that the server can register functions to be called, the arguments of which are detected from type annotations.

A timeout on the bank (TODO) prevents clients from preventing other clients from connecting.
