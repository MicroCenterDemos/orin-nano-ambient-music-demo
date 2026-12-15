# Ambient VLM Music — Store Setup and Operation Guide

Ambient VLM Music uses a USB camera to turn hand, body, and face movement into ambient bell tones. This guide is for a Jetson Orin Nano Developer Kit configured with an NVMe SSD, an attached DisplayPort monitor, a USB webcam, and USB audio.

> **Warning:** Installing Jetson Linux erases the selected NVMe SSD. Back up anything important first.

## What the demo does

- **Hands mode:** Left/right movement selects pitch. Hand openness affects note strength.
- **Body mode:** Wrist position selects pitch. Wrist movement triggers notes.
- **Face mode:** Head position selects pitch. Mouth opening affects note strength.
- Vertical movement can control volume, reverb, brightness, or delay.
- The control panel also includes mute, tracking sensitivity, sound effects, and a background drone.

## What you need

- Jetson Orin Nano Developer Kit and included 19 V power supply
- NVMe SSD installed in an M.2 Key-M connector
- DisplayPort monitor and cable
- USB keyboard and mouse
- USB webcam
- USB stereo audio device and powered speakers or headphones
- Internet connection
- A separate Windows, macOS, or Linux computer with at least 25 GB free
- USB flash drive, 16 GB or larger
- This complete project folder

USB audio is recommended. The application automatically prefers a compatible USB stereo output.

---

# Part 1 — Install Jetson Linux on the NVMe SSD

Skip to Part 2 if the Jetson already starts Ubuntu from its NVMe SSD.

**Part 1 below basically walks through the NVMe monitor-attached Quick setup guide below, I highly recommend just using that guide for the Orin setup and OS installation**:

https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/quick_start.html

## 1. Install the NVMe SSD

1. Shut down the Jetson.
2. Unplug its power and all other cables.
3. Insert the NVMe SSD into an M.2 Key-M connector at a slight angle.
4. Lower it onto the matching standoff and install the retaining screw.
5. Do not force the SSD or overtighten the screw.

The SSD must be installed before the Jetson Linux installer starts.

## 2. Check the Jetson firmware

JetPack 7.2.1 requires JetPack 6-generation UEFI/QSPI firmware.

1. Connect the DisplayPort monitor and USB keyboard.
2. Connect the included 19 V power supply. The Jetson starts automatically.
3. Repeatedly press **Esc** when the NVIDIA logo appears.
4. Find the firmware version near the top of the UEFI screen.
5. If the version is **36.x or newer**, continue below.
6. If it is older than **36.0**, complete NVIDIA's JetPack 6.x Update Path before continuing:


## 3. Create the Jetson installer USB

Complete these steps on another computer.

1. Download the current JetPack 7.2.1 Jetson ISO (`r39.2.1`) from NVIDIA:

   https://developer.nvidia.com/embedded/jetpack/downloads

2. Download and install balenaEtcher:

   https://etcher.balena.io/#download-etcher

3. Insert a USB flash drive that is at least 16 GB.
4. In balenaEtcher, choose **Flash from file** and select the Jetson ISO.
5. Choose **Select target** and select the USB flash drive.
6. Choose **Flash** and wait for it to finish.

Do not copy the ISO onto the USB drive like a normal file. Starting with JetPack 7.2, the ISO is written to a USB drive and then installs Jetson Linux onto the NVMe SSD.

## 4. Boot the monitor-attached installer

With the Jetson powered off, connect:

1. DisplayPort monitor
2. USB keyboard and mouse
3. Bootable Jetson installer USB
4. Network cable, if available
5. Included 19 V power supply last

When the NVIDIA logo appears:

1. Repeatedly press **Esc**.
2. Select **Boot Manager** and press **Enter**.
3. Select the USB flash drive and press **Enter**.

## 5. Confirm the firmware update

If the installer asks to update QSPI/UEFI firmware, press **Y within 30 seconds**. This prompt is easy to miss.

Wait for both firmware-update passes. The Jetson may restart during or after them. This is normal. Do not unplug it. If the prompt times out, restart the installation and press **Y** when asked.

## 6. Install to the NVMe SSD

1. Select **Install Jetson ISO r39.2.1**.
2. Select the installed **NVMe SSD** as the target.
3. Verify the drive carefully; it will be erased.
4. Confirm the installation.
5. Wait for completion and restart when prompted.
6. Remove the installer USB when prompted.

## 7. Finish Ubuntu setup

Follow the screen prompts to accept the license, choose the language, keyboard and time zone, connect to the network, and create the username and password. Record the credentials for the demo operator.

**CREDENTIALS:**
!!!  For name and username use: microcenter    !!!
!!!  For password use: THIS WILL BE SENT TO YOU PHYSICALLY !!!

After logging in:

1. Click the power-mode indicator in Ubuntu's top bar.
2. Select **Power Mode**.
3. Choose **MAXN SUPER**.

Use the included power supply and adequate cooling.

Note: You will need to set the date and time corresponding to your micro center location to use the internet.

---

# Part 2 — One-click demo setup

The project now includes an automatic installer and launcher. The installer downloads the required Ubuntu and Python libraries, creates a private Python environment, checks the installation, creates a normal desktop icon, and starts the demo.

Navigate to this github repo on the jetson through your browser of choice, Firefox is recommended.

## 8. Copy the project folder to the Jetson

1. On the Jetson, open this GitHub page in Firefox, press the green **Code** button, and choose **Download ZIP**.
2. Unzip it and move the unzipped folder onto the Ubuntu Desktop.

The folder name does not matter; no renaming is needed. Keep all the files together in that folder.

## 9. Connect the demo equipment

Before setup, connect:

- USB webcam
- USB stereo audio device
- Powered speakers or headphones
- DisplayPort monitor
- Keyboard and mouse
- Internet connection

Turn the physical speaker volume down for the first test.

## 10. Run the automatic setup

1. Open the project folder on the Desktop.
2. Right-click an empty area inside the folder window and choose **Open in Terminal**.
3. Type this and press **Enter**:

```bash
bash setup-and-launch.sh
```

4. Enter the Ubuntu administrator password when asked.

(Ubuntu's Files window will not run the **Install Ambient VLM Music.desktop** icon if you double-click it inside the folder. If you prefer an icon, copy it onto the Desktop itself, right-click it, choose **Allow Launching**, then double-click it.)

Setup also corrects the Jetson's date and time automatically. A wrong clock is a common cause of "Release file ... is not valid yet" errors.

The password does not appear while being typed. This is normal. Press **Enter** when finished.

First-time setup may take several minutes. It automatically:

- Updates Ubuntu's package list
- Installs Python, PortAudio, ALSA, camera, and graphical support libraries
- Creates `.venv`, a private Python environment inside the project folder
- Downloads NumPy, PyQt6, OpenCV, MediaPipe, SoundDevice, Pedalboard, and Pillow
- Tests that the required Python modules load
- Creates an **Ambient VLM Music** icon on the Desktop and in the application menu
- Starts the demo

Setup details are saved here:

```text
~/.local/state/ambient-vlm-music/setup.log
```

> **MediaPipe note:** Package availability depends on JetPack, Ubuntu, Python, and ARM64 compatibility. If setup reports `No matching distribution found for mediapipe`, that JetPack/Python combination needs a compatible ARM64 MediaPipe build. Save the setup log for the demo maintainer. The application cannot track hands, body, or face without MediaPipe.

## 11. Start the demo after setup

For normal use, double-click **Ambient VLM Music** on the Ubuntu Desktop or open it from the application menu.

The normal launcher checks the private environment before every start. If required software is missing, it reopens the setup process automatically.

Runtime errors are written here:

```text
~/.local/state/ambient-vlm-music/run.log
```

## 12. No Sleep

Open up the terminal and copy and paste these commands that will make it so the device never goes to sleep and the monitor never blanks:

```bash
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target && gsettings set org.gnome.desktop.session idle-delay 0 && gsettings set org.gnome.desktop.screensaver lock-enabled false && gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type 'nothing' && gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-battery-type 'nothing' && if [ "$XDG_SESSION_TYPE" = "x11" ]; then xset s off && xset s noblank && xset -dpms && mkdir -p ~/.config/autostart && printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Disable Screen Blanking' "Exec=sh -c 'xset s off; xset s noblank; xset -dpms'" 'X-GNOME-Autostart-enabled=true' > ~/.config/autostart/disable-blanking.desktop; fi; echo '===== VERIFICATION ====='; echo "Session: $XDG_SESSION_TYPE"; echo "Idle timeout: $(gsettings get org.gnome.desktop.session idle-delay) (expected: uint32 0)"; echo "Screen lock: $(gsettings get org.gnome.desktop.screensaver lock-enabled) (expected: false)"; echo "AC sleep: $(gsettings get org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type) (expected: nothing)"; echo "Suspend: $(systemctl is-enabled suspend.target) (expected: masked)"; if [ "$XDG_SESSION_TYPE" = "x11" ]; then xset q | grep -A 3 'DPMS'; echo "Autostart: $(test -f ~/.config/autostart/disable-blanking.desktop && echo configured || echo missing)"; fi
```

The output should look something like this:
```bash
===== VERIFICATION =====
Session: x11
Idle timeout: uint32 0 (expected: uint32 0)
Screen lock: false (expected: false)
AC sleep: 'nothing' (expected: nothing)
Suspend: masked (expected: masked)
DPMS is Disabled
Autostart: configured
```


---

# Part 3 — Store operation

## Start-of-day procedure

1. Make sure the webcam, USB audio device, monitor, keyboard, mouse, and speakers are connected.
2. Turn the physical speaker volume low.
3. Power on the Jetson and log in.
4. Confirm **MAXN SUPER** is selected.
5. Double-click **Ambient VLM Music**.
6. Test Hands mode before inviting customers.
7. Raise the speaker volume to a comfortable level.

## Hands mode

Hands mode is the default and simplest public demonstration.

- Move a hand left or right to change pitch.
- Open the hand more for a stronger note.
- Move the hand vertically to change the selected **Y AXIS** effect.
- Up to two hands can be tracked.

## Body mode

1. Click **BODY**.
2. Step back until the camera sees the upper body and both wrists.
3. Move wrists left or right to change pitch.
4. Wrist movement triggers notes.
5. Vertical wrist position changes the selected **Y AXIS** effect.

## Face mode

1. Click **FACE**.
2. Face the camera in good lighting.
3. Move the head left or right to change pitch.
4. Open the mouth for stronger notes.
5. Move the head vertically to change the selected **Y AXIS** effect.

## Main controls

- **HANDS / BODY / FACE:** Selects tracking mode.
- **Y AXIS:** Assigns vertical movement to Volume, Reverb, Brightness, or Delay.
- **MUTE:** Silences output.
- **REVERB / DELAY / TONE:** Changes the sound.
- **TRACKING:** Changes movement sensitivity and minimum time between notes.
- **DRONE:** Adds a sustained background tone.
- **Gear button:** Selects camera, audio output, and mirrored video.

Recommended public-demo starting settings:

- Mode: **HANDS**
- Y AXIS: **Volume**
- Drone: **Off**
- Speaker volume: Low to moderate
- Lighting: Bright and even
- Background: Plain when possible

## End-of-day procedure

1. Close the application with the window's **X**.
2. Open the Ubuntu system menu.
3. Choose **Power Off / Log Out**, then **Power Off**.
4. Wait for shutdown to finish before disconnecting power.

Do not unplug a running Jetson. Sudden power loss can damage files on the NVMe SSD.

---

# Troubleshooting

## The installer icon opens as text or does nothing

Use the Terminal method from step 10 instead: right-click inside the project folder, choose **Open in Terminal**, and run `bash setup-and-launch.sh`.

## "Release file ... is not valid yet"

The Jetson's clock is wrong. Setup tries to fix it automatically. If it still fails, open **Settings > System > Date & Time**, turn on **Automatic Date & Time** (or set it by hand), then run setup again.

## Automatic setup stops

Read or provide this file to the maintainer:

```text
~/.local/state/ambient-vlm-music/setup.log
```

Confirm that the Jetson has internet access and that the Ubuntu password was entered correctly. If the error names MediaPipe or says `no matching distribution`, use a MediaPipe ARM64 build compatible with the installed JetPack and Python release.

## No camera image

1. Connect the webcam directly to a Jetson USB port.
2. Close other programs that may use it.
3. Click the app's **gear button** and select the webcam.
4. Disconnect and reconnect the webcam, then restart the app.

For a device check, open Terminal and run:

```bash
v4l2-ctl --list-devices
```

## Camera works but tracking does not

- Use bright, even lighting.
- Keep the tracked hands, face, or body inside the camera image.
- Avoid a bright window behind the participant.
- In Body mode, step back until shoulders, arms, and wrists are visible.
- Check the setup log to confirm MediaPipe installed successfully.

## No sound

1. Connect the USB audio device before launching the app.
2. Confirm the speakers are powered and **MUTE** is off.
3. Click the **gear button** and select the USB audio output.
4. Open Ubuntu **Settings > Sound** and select the USB device.
5. Restart the application after changing hardware.

The application requires a compatible stereo ALSA output. USB audio is recommended because monitor audio may not appear as a usable output.

## Sound is distorted or too loud

- Lower the physical speaker volume first.
- Lower the app's Volume control.
- Turn off Drone while testing.
- Avoid rapidly triggering many overlapping notes.

## The app closes immediately

Check:

```text
~/.local/state/ambient-vlm-music/run.log
```

To see the error live, right-click inside the project folder, choose **Open in Terminal**, and run:

```bash
bash launch.sh
```

## The demo is slow

- Select **MAXN SUPER**.
- Confirm the Jetson has adequate cooling.
- Close unnecessary programs.
- Do not run other AI models during the demo.
- Use a webcam that supports 1280x720 at 30 FPS.

## NVMe SSD is missing during Jetson installation

- Power off and unplug the Jetson.
- Reseat the SSD in the M.2 Key-M connector.
- Confirm it is NVMe, not M.2 SATA.
- Confirm the retaining screw holds it flat without bending it.

## Jetson installer does not start

1. Restart the Jetson.
2. Repeatedly press **Esc** at the NVIDIA logo.
3. Open **Boot Manager**.
4. Select the installer USB explicitly.

If installation fails later, the 30-second firmware confirmation may have timed out. Restart and press **Y** when asked.

---

# Technical notes

The application starts from `main.py`. OpenCV captures a mirrored 1280x720 camera stream at 30 FPS. MediaPipe runs hand, pose, and face tracking in worker threads. Horizontal position maps to pentatonic MIDI-note ranges, and vertical position controls the selected effect. NumPy synthesizes bell and drone waveforms, Pedalboard applies reverb and delay, and SoundDevice sends 48 kHz stereo audio through ALSA.

The project includes `vlm.py`, an experimental Ollama worker, but `main.py` does not import or start it. Ollama is not required for the current demo.

# Official NVIDIA guide

This README condenses NVIDIA's attached-monitor, NVMe-target quick-start process. If NVIDIA changes the JetPack installation method, follow the current official guide:

https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/quick_start.html
