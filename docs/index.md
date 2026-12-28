---
title: tabcmd
layout: docs
permalink: /docs/index.html
---

Tableau provides the tabcmd command-line interface that you can use to automate site administration tasks on your Tableau Cloud or Tableau Server site. For example, you can use tabcmd to create or delete users, projects, and groups.
This new version of tabcmd supports signing in with both Personal Access Tokens and passwords.

* TOC
{:toc}


## Install tabcmd {#install_tabcmd}
You can download and run tabcmd 2.0 as an executable file, or install it on the command line with pip.

### Download and run (recommended)
Packaged apps are available for the latest release at (https://github.com/tableau/tabcmd/releases)
* For Windows, download tabcmd.exe
* For macOS, download tabcmd-mac.zip
* For Linux, download tabcmd

### Install with pip 
To run tabcmd manually as a python module, you can install the latest stable version from PyPI:

```shell
pip install tabcmd
```

### Install from the development branch
You can install from the development branch for a preview of upcoming features. Run the following command to install from the development branch:

```shell
pip install git+https://github.com/tableau/tabcmd.git@development
```

<div class="alert alert-info">
<strong>Important</strong>: Don’t use the version from the development branch for production code. The methods in the development version are subject to change at any time.</div>

### Install the older tabcmd client
If you would like to install an older version of tabcmd, you can continue to follow the instructions at https://help.tableau.com/current/server/en-us/tabcmd.htm#tabcmd-install

## TLS 1.3 and post-quantum (ML-KEM) requirements {#tls_requirements}

Tableau services are moving to post-quantum TLS: TLS 1.3 with the ML-KEM key exchange. Tableau Cloud already accepts only TLS 1.3 and later and will soon require ML-KEM. Tableau Server customers are strongly encouraged to adopt the same setup. tabcmd leaves TLS to the Python `requests` and `urllib3` libraries and Python's built-in `ssl` module. It does not choose a TLS version, cipher, or key exchange group, so there are no tabcmd options to change. A connection to a service that requires ML-KEM succeeds only when the Python used by tabcmd is built against **OpenSSL 3.5 or later**.

How you meet this requirement depends on how you installed tabcmd:

* **Standalone executable:** The executable bundles its own Python and OpenSSL. Download a release that includes OpenSSL 3.5 or later (version to be announced) from (https://github.com/tableau/tabcmd/releases).
* **pip install:** tabcmd uses the Python you installed it with. Check your Python's OpenSSL version as described below. If it is older than 3.5, install a Python built against OpenSSL 3.5 or later, create a new virtual environment with it, and run `pip install tabcmd` again.

Python builds linked to older versions of OpenSSL, or to LibreSSL, cannot negotiate ML-KEM. One common example is the Python that ships with macOS, which uses LibreSSL.

### Troubleshooting connection failures

When tabcmd connects to a service that requires TLS 1.3 with ML-KEM from an unsupported Python, sign in may fail with one of these symptoms:

* An `SSLError` during login
* Messages that mention a handshake failure, such as `SSLV3_ALERT_HANDSHAKE_FAILURE`
* Messages that mention a protocol version alert, such as `TLSV1_ALERT_PROTOCOL_VERSION`

If you see these errors even though your certificates are correct, check your Python's TLS support as described next.

### Check your Python's TLS support

Run the following to see which SSL library your Python uses and whether it supports TLS 1.3:

```shell
python -c "import ssl; print(ssl.OPENSSL_VERSION); print(ssl.HAS_TLSv1_3)"
```

The first line should show OpenSSL 3.5 or later (for example, `OpenSSL 3.5.1 1 Jul 2025`) and the second should be `True`. If it reports LibreSSL or an earlier OpenSSL version, or `False`, that Python cannot connect to services that require ML-KEM.

### Proxies

If you connect through a proxy (see the `-x`/`--proxy` option) that inspects TLS traffic, the proxy must also support TLS 1.3 and ML-KEM. Contact your network administrator if connections fail on a supported Python.

## Logging in

You can log in to the tabcmd CLI in one of four ways. Users on Tableau Cloud or Tableau Server with multi-factor authentication (MFA) must use the personal access token (PAT) method.

  * Log in with `--username` but not `--password`, and tabcmd prompts for the password to be entered 

  * Log in using `--passwordfile` instead of `--password`

  * Log in with a personal access token (PAT)

  * Log in with `--password` and the password value listed in the command line. This is the simplest way to log in but it is the least secure and not recommended.

<div class="alert alert-info">
<strong>Tip</strong>: If your password or PAT has <a href="https://en.wikipedia.org/wiki/Delimiter">delimiters</a> or certain special characters, the command line might not correctly send your password or PAT to the server. These characters must be escaped. 

Special characters can be:

* comma (,)
* semicolon (;)
* equals (=)
* space ( )
* tab (    )
* plus (+)
* semi-colon (;)
* ellipsis (...)

The escape character to use depends on your operating system (OS). For example, the caret (^) is an escape character on Windows. To use the caret, you must escape it with itself (^) or by enclosing in double quotes. For example: 

    --username "tom^harry"
    --username tom^^harry

For more information about escaping characters for your OS, see <a href="https://ss64.com/nt/syntax-esc.html">How-to: Escape Characters, delimiters and Quotes (Windows)</a>, <a href="https://ss64.com/osx/syntax-quoting.html">How-to: Escape Characters, delimiters and Quotes (Mac)</a>, or <a href="https://ss64.com/bash/syntax-quoting.html">How-to: Escape Characters, delimiters and Quotes (Linux)</a>.
</div>


## Examples
The following command demonstrates starting a session:

```shell
tabcmd login -s <https://online.tableau.com> -t mysite -u authority@email.com -p password
```

Here’s how to start a session and delete a workbook with one command. You don’t need login here:

```shell
tabcmd delete "Sales_Workbook" -s <https://online.tableau.com> -t campaign -u admin@email.com -p password
```

The options -s, -t, -u, and -p are among the tabcmd global variables, which can be used with any command.

For more information, see [tabcmd Commands](tabcmd_cmd).

## Log file
Full log information is written to the `tabcmd.log` file. This file is included in the directory where the tabcmd program is running.
