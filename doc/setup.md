# Setup

## Fairphone 4

![Fairphone 4 Setup](./img/fp4_setup.jpg)

The probe is placed in the upper left corner of the Fairphone's Snapdragon 750G SoC.
The metal shielding above the SoC and neighbouring components was removed and the SoC's plastic package was removed with a precision mill.
A [Langer EMV RF-B 3-2 H-Field 30 MHz - 3 GHz penprobe](https://www.langer-emv.de/en/product/rf-passive-30-mhz-up-to-3-ghz/35/rf2-set-near-field-probes-30-mhz-up-to-3-ghz/272/rf-b-3-2-h-field-probe-30-mhz-up-to-3-ghz/15) is used for measurements.
The position is determined by the rough position of the two ARM Cortex A-77 cores as shown in a die shot.
The display, which would normally cover the SoC can be connected and placed vertically on the phone (see image) or next to the phone.
For triggering, the phone's vibration motor can be used.
A more efficient way to trigger is the I2C communication between the SoC and the IC responsible for controlling the vibration motor.
This was used for measurements where the phone ran postmarketOS instead of Android.
If the phone runs Android, the OS seems to use the I2C bus independently, which would interfer with measurements.
The phone's PCB is documented [here](https://www.fairphone.com/wp-content/uploads/2022/09/FP4_Information-for-repairers-and-recyclers.pdf).

## Raspberry Pi 4

![Raspberry Pi 4 Setup](./img/rpi4_setup.jpg)

All Raspberry Pi 4 datasets were recorded with a [Langer EMV RF-U 2.5-2 H-Field 30 MHz - 3 GHz penprobe](https://www.langer-emv.de/en/product/rf-passive-30-mhz-up-to-3-ghz/35/rf1-set-near-field-probes-30-mhz-up-to-3-ghz/270/rf-u-2-5-2-h-field-probe-30-mhz-up-to-3-ghz/11) placed on the decoupling capacitor of the Raspberry Pi.
The probe placed on the die is not used for the attack.
The metal shield above the die and capacitors was removed.
For convenience, a GPIO trigger was used, but as the traces show, this would not be necessary.