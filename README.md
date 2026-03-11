# Dilithium Side-Channel Resistance

A Python-based implementation and evaluation tool for the Dilithium post-quantum cryptographic algorithm, with a specific focus on analyzing side-channel resistance and computational efficiency. 

This repository provides the necessary tools to execute Dilithium operations while allowing researchers to evaluate its resilience against side-channel vulnerabilities. It is also designed to help extract critical performance metrics, such as execution time and energy consumption, across different versions of the algorithm.

## Project Structure

* `dilithium_py/`: Contains the core Python implementation modules for the Dilithium algorithm.
* `Dilithium-Side-Channel-Resist.py`: The main execution script used to run the algorithm, apply side-channel countermeasures, and generate logs.
* `requirements.txt`: Python package dependencies required to run the project.

## Features

* **Post-Quantum Signatures:** Implements the Dilithium digital signature scheme for secure cryptographic testing.
* **Side-Channel Mitigation:** Structured to test, implement, and validate resistance against potential side-channel vectors (e.g., timing attacks, power analysis).
* **Performance & Energy Profiling:** Capable of benchmarking the algorithm to calculate energy consumption and output detailed performance data for further research.

## Installation

1.  Clone the repository to your local machine:
    ```bash
    git clone [https://github.com/almulla311/Dilithium-Side-Channel-Resist.git](https://github.com/almulla311/Dilithium-Side-Channel-Resist.git)
    cd Dilithium-Side-Channel-Resist
    ```

2.  Install the required dependencies:
    ```bash
    pip install -r requirements.txt
    ```

## Usage

Run the main script to initiate the Dilithium key generation, signing, and verification processes:

```bash
python Dilithium-Side-Channel-Resist.py
