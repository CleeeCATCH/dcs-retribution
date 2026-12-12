# MiG-31BM and MiG-31K for DCS Retribution

Install the MiG-31BM&K v1.1.4 + FC3 Fix and the CCA missile mod in DCS. The
MiG-31BM's Retribution presets use CCA's payload IDs. Apply
[cca-pylons.patch](cca-pylons.patch) to the installed MiG mod so DCS lists the
same stores on the BM's pylons.

Back up `Scripts/MiG-31BM.lua` in the installed mod directory. In Git Bash or a
terminal opened in that directory, run the following command using the path to
the patch from this repository.

```sh
git apply --ignore-space-change "/path/to/cca-pylons.patch"
```

Restart DCS and select **MiG-31BM & K (v1.1.4 + FC3 Fix, CCA)** in Retribution's
new campaign wizard. In Slava Ukraini, enabling this option selects the BM at
Mozdok. The MiG-31K uses the Kinzhal stores supplied by the aircraft mod.
