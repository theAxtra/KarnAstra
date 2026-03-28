"""
setup.py
KarnAstra — installation and 'Arise Karnastra' command registration.

After running: pip install -e .
The command 'Arise Karnastra' (and 'karnastra') will be available
in any Windows CMD or PowerShell window, from any directory.
"""

from setuptools import setup, find_packages

setup(
    name="karnastra",
    version="1.0.0",
    description="KarnAstra — Personal Windows Security Tool. Lock apps, files, and folders with SHA-512 protection.",
    author="KarnAstra",
    python_requires=">=3.10",
    packages=find_packages(),
    install_requires=[
        "watchdog>=3.0.0",
        "psutil>=5.9.0",
        "pywin32>=306; sys_platform=='win32'",
        "wmi>=1.5.1; sys_platform=='win32'",
    ],
    entry_points={
        "console_scripts": [
            # Primary dramatic launch command
            "Arise Karnastra=karnastra.cli:main",
            # Fallback standard command
            "karnastra=karnastra.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "Operating System :: Microsoft :: Windows",
        "Topic :: Security",
        "Environment :: Console",
    ],
)
