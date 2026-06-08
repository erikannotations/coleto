from setuptools import setup, find_packages

setup(
    packages=find_packages(),
    name="coleto",
    version="0.2.0",
    author="Christof Schöch and Erik Ketzan",
    author_email="erik.ketzan@kcl.ac.uk",
    description="A collation tool for the comparison of two variant texts.",
    license="MIT",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    python_requires=">=3.8",
    install_requires=[
        "pandas>=1.3.0",
        "numpy>=1.21.0",
        "scipy>=1.7.0",
        "Levenshtein>=0.12.2",
        "charset-normalizer>=2.0.0",
        "pygal>=2.4.0",
        "PyYAML>=5.4.1",
        "nltk>=3.6.0",
    ],
)
