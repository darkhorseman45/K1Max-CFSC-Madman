# English CFS-C Console
[Wiki Home](Home.md)

The U17 English add-on (included in RC5.2 U22) translates known native Creality CFS-C diagnostic
messages in the Guppy console, Guppy mirror, and Fluidd. Native commands, sensor
values, safety behavior, and error codes are unchanged. Raw firmware logs remain
in their original language.

- [Installation, verification, and restoration](../addons/english-console/README.md)
- [Translation dictionary](../addons/english-console/source/translations.json)

For legacy U17 only (not U22), after installing RC5 in either passive or permanent root mode, go to
`addons/english-console` in the extracted release on the printer, and run:

```sh
python3 install.py check
python3 install.py install
python3 install.py status
```

Reload Fluidd. Use the read-only `KMAX_CFS_STATUS` diagnostic to see the
translated display messages. To remove the add-on, use `python3 install.py restore`.
The add-on does not require a firmware restart. The native stock screen is not
translated. Unknown phrases and underlying logs are preserved.
