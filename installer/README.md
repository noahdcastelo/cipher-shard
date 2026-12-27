# How to install CipherShard

You only need to install CipherShard once. If you’ve already installed it, skip to [step 3](#3-open-ciphershard).

## 1. Open the `installer` folder

In the project folder, open `installer`. You’re in the right place if you see `win.bat` and `linux.sh`. On Windows, they may appear as `win` and `linux`.

<details>
<summary><strong>I haven’t downloaded the project yet</strong></summary>

1. On the [project’s GitHub page](../), click **Code**, then **Download ZIP**.
2. Open **Downloads** and right-click the file you downloaded.
3. On Windows, choose **Extract All** and click **Extract**. On Linux, choose **Extract Here**.
4. Open the extracted folder. When you see `installer` alongside `generator.py` and `requirements.txt`, open `installer`.

Leave the files in the folders they were extracted to.

</details>

## 2. Install the program

You’ll need a 64-bit system and an internet connection. **Click your operating system** to see the instructions.

<details>
<summary><strong>Windows</strong></summary>

1. With the `installer` folder open, press <kbd>Alt</kbd> + <kbd>D</kbd> to select the address bar.
2. Type `powershell` and press <kbd>Enter</kbd>. A PowerShell window will open in that folder.
3. Copy the line below, paste it into PowerShell with <kbd>Ctrl</kbd> + <kbd>V</kbd>, and press <kbd>Enter</kbd>.

   ```powershell
   .\win.bat --install-cli
   ```

   `.\win.bat` starts the Windows installer. The `--install-cli` option installs the `ciphershard` command for your user account so you can run it from any folder.

Wait for the `Application:` and `Command:` lines to appear. They show where the program was installed.

</details>

<details>
<summary><strong>Linux (Kali, Debian, or Ubuntu)</strong></summary>

1. In the `installer` folder, right-click an empty area and choose **Open in Terminal** or **Open Terminal Here**.
2. Copy the line below, paste it into the terminal with <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>V</kbd>, and press <kbd>Enter</kbd>.

   ```bash
   bash linux.sh --install-cli
   ```

   `bash linux.sh` starts the Linux installer. The `--install-cli` option installs the `ciphershard` command for your user account so you can run it from any folder.

3. If Linux asks for permission to install packages, type your account password and press <kbd>Enter</kbd>. It’s normal for nothing to appear as you type.
Wait for the `Application:` and `Command:` lines to appear. They show where the program was installed.

</details>

If you see a warning, [see how to resolve it](#if-something-goes-wrong) before continuing.

## 3. Open CipherShard

On Windows, open the **Start** menu and search for **PowerShell**. On Linux, open the **Terminal** app.

In a **new window**, type the command below and press <kbd>Enter</kbd>.

```text
ciphershard
```

When you see `Salt:`, **CipherShard is running**. This is the program’s first input field.

Next time, just type `ciphershard` in the terminal.

---

## If something goes wrong

<details>
<summary><strong>The terminal can’t find win.bat or linux.sh</strong></summary>

Make sure you extracted the ZIP file. If you see `generator.py` and `requirements.txt`, open the `installer` folder. Open a terminal in that folder and repeat step 2.

On Linux, if you don’t see **Open in Terminal**, open the **Terminal** app. Type `cd` followed by a space, drag the `installer` folder icon into the window, and press <kbd>Enter</kbd>.

</details>

<details>
<summary><strong>Windows displayed “Python is now installed”</strong></summary>

Windows installed Python, one of the components CipherShard needs to run. Close PowerShell and repeat step 2 to finish installing CipherShard.

</details>

<details>
<summary><strong>Windows displayed “Add this directory to your user PATH”</strong></summary>

Windows needs to know where to look for the `ciphershard` command.

1. Copy the path that appears after `Add this directory to your user PATH:`.
2. Open the **Start** menu and search for **Edit environment variables for your account**. Open the search result.
3. Under **User variables**, look for **Path**.
   - If you find **Path**, click **Edit**, then **New**. Paste the path without deleting the other entries.
   - If **Path** doesn’t exist, click **New**. Type `Path` in the name field and paste the path into the value field.
4. Click **OK** in each settings window. Close PowerShell and return to [step 3](#3-open-ciphershard).

</details>

<details>
<summary><strong>Linux displayed “Add this directory to your user PATH”</strong></summary>

The terminal also needs to look for commands in `~/.local/bin`.

1. Type `echo "$SHELL"` and press <kbd>Enter</kbd>. If the output ends in `bash`, use the `.bashrc` file. If it ends in `zsh`, use `.zshrc`.
2. Open your home folder in the file manager and press <kbd>Ctrl</kbd> + <kbd>H</kbd> to show hidden files.
3. Open the specified file in a text editor. If it doesn’t exist, create it in that folder, keeping the leading dot in the filename.
4. Paste the following line at the end of the file only once, then save the file.

   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   ```

5. Close the terminal and return to [step 3](#3-open-ciphershard).

</details>

<details>
<summary><strong>The terminal doesn’t recognize ciphershard</strong></summary>

Close all terminal windows and open a new one. If the command still doesn’t work, repeat step 2 and check the last message. If you see `Add this directory to your user PATH`, open the instructions above for your operating system.

</details>

<details>
<summary><strong>I see “another command takes precedence in PATH”</strong></summary>

The terminal found another program with the same name. Before opening CipherShard, compare the path in the warning with the one on the `Command:` line. Check which program is already installed before changing the folder order or removing files.

</details>

## How installation works

<details>
<summary><strong>What do the installer messages mean?</strong></summary>

The installer looks for 64-bit Python 3.11 or later. If necessary, it tries to download a compatible version.

| Message | What’s happening |
| --- | --- |
| `[1/3]` | Creates or reuses the `.venv` folder, which keeps CipherShard’s libraries separate from those of other programs. |
| `[2/3]` | Checks library versions, downloads any missing libraries, and verifies the downloaded files against the hashes in [`requirements.txt`](../requirements.txt). |
| `[3/3] Environment verified.` | Confirms that the environment is ready and that [`generator.py`](../generator.py) can display the help text. The installer then copies the files. |
| `Application:` | Shows the folder where the program was installed. |
| `Command:` | Shows the file the terminal runs when you type `ciphershard`. |

</details>

<details>
<summary><strong>What does each file in the installer folder do?</strong></summary>

| File | Purpose |
| --- | --- |
| [`win.bat`](./win.bat) | Starts the installation on Windows. Looks for Python and, if necessary, tries to install version 3.13 for your user account. |
| [`linux.sh`](./linux.sh) | Starts the installation on Linux. Looks for Python and can use the system package manager or the `uv` tool to get it. |
| [`setup_env.py`](./setup_env.py) | Sets up the environment on both systems, installs the libraries, copies the files, and creates the `ciphershard` command. |
| [`uv-bootstrap.txt`](./uv-bootstrap.txt) | Specifies which version of `uv` to download and how to verify the file. The Linux installer uses it only when it needs to install the tool temporarily. |
| `README.md` | This installation guide. |

</details>
