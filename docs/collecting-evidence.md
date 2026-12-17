# Collecting Wi-Fi evidence from your Mac

Thank you for helping. This takes about five minutes. You will run one
command that scans the Wi-Fi networks around your Mac and saves the results
to a file on your Desktop, then send that file back.

The command only reads Wi-Fi scan results and changes no settings. On macOS
12.2 and earlier nothing needs installing; newer versions need Apple's free
developer tools, as described below.

## What you need

- The file `airport-scan.pyz`, sent to you by the person who asked for your
  help. Save it in your **Downloads** folder.
- Your macOS version: Apple menu  > **About This Mac**.
- Wi-Fi turned on. You do not need to be connected to a network.

## Step 1: Open Terminal

Open **Finder** > **Applications** > **Utilities** > **Terminal**.

## Step 2: Run the command for your macOS version

Copy the lines for your version, paste them into Terminal, and press
**Return**.

### macOS 10.7 (Lion) through 12.2 (Monterey)

```sh
cd ~/Downloads
/usr/bin/python2.7 airport-scan.pyz --collect-evidence ~/Desktop --archive
```

### macOS 12.3 (Monterey) through 14 (Sonoma)

These versions no longer include Python 2. First set up Apple's Python 3
(only needed once):

```sh
/usr/bin/python3 --version
```

If a window offers to install the **command line developer tools**, click
**Install**, wait for it to finish, and run the line again. Then:

```sh
/usr/bin/python3 -m pip install --user pyobjc-framework-CoreWLAN
```

Now run the collection:

```sh
cd ~/Downloads
/usr/bin/python3 airport-scan.pyz --collect-evidence ~/Desktop --archive
```

On macOS 13 and later, a window may ask to let **Python** use your location.
Click **Allow**, then run the last line again. (macOS treats Wi-Fi scan
details as location information. Nothing is sent anywhere.)

### macOS 10.6 (Snow Leopard) or earlier

These are not supported yet. Please reply with your exact macOS version
instead.

## Step 3: Check the result

It takes a few seconds. When it finishes, the last lines look like this:

```text
captured 23 networks
It contains nearby network names and router addresses; share it privately, not publicly.
Done. Send this file: /Users/you/Desktop/evidence_10.15.8_19H2036_20261217T174139Z.tar.gz
```

The last line names the file to send.

A file named `evidence_….tar.gz` and a folder with the same name are now on
your Desktop.

If it also says **some steps failed**, that is expected on some Macs and is
useful information. Send the file anyway.

## Step 4: Send the file back

Send the `evidence_….tar.gz` file to the person who asked you, the same way
you received `airport-scan.pyz` (email, AirDrop or a shared folder). You can
delete the folder and both files from your Mac afterwards.

Please do not post the file publicly (for example in a GitHub issue).

## What the file contains

- The names (SSIDs) of Wi-Fi networks your Mac can see, including your
  neighbours'.
- The hardware addresses (BSSIDs) of nearby routers. Public databases can
  link these to a street address, so treat the file as private.
- Signal strength, channel and security type for each network.
- Your Mac's model, macOS version, Wi-Fi card details, computer name and
  Python version.

It contains no passwords, browsing data or files.

### Prefer to keep network names private?

Add `--sanitize` to the end of the command. Network names and router
addresses are replaced with stand-ins such as `NET_0001`, and the Wi-Fi card
report and computer name are left out. The result is a little less useful
but still helpful, and is safer to share.

## If something goes wrong

| What you see | What to do |
|---|---|
| `No such file or directory` mentioning `python2.7` | Your Mac is probably macOS 12.3 or later; use that section above. |
| `can't open file 'airport-scan.pyz'` | The file is not in Downloads. Type the command up to `/usr/bin/python2.7 ` (or `python3 `), drag `airport-scan.pyz` from Finder into the Terminal window, then type ` --collect-evidence ~/Desktop --archive` and press Return. |
| `CoreWLAN capture failed` | Send the file anyway; the reason is recorded inside it. |
| Anything else | Copy everything shown in the Terminal window and send it along with your macOS version. |
