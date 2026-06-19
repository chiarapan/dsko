# Prepare Band Structure

It can be challenging to identify the correct starting band for proper decoding mask configuration.
Therefore, this preparation method has been implemented to help with this process.

| keyword | description |
| ---------- | ---------- |
|  -c INPUT  | Path to the input band structure file |
|  --show    | Show band structure during run  |

## Run script

```bash
dsko prepare -c input.yaml
```

where `input.yaml` is the configuration file used to plot the decoding mask.

## Output

The output images look like this:
The <span style="background-color:grey;color:blue">blue line</span> stands for the HOMO band and the <span style="background-color:black;color:red">red line</span> stands for the LUMO band, respectively. The <span style="background-color:black;color:yellow">yellow dots</span> represent the decoding mask.

![Prepared_DM_image](./assets/homo_lumo_bs.png "")
