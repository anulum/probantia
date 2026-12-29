<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — changelog entry
-->

The package writes down a run of a program. Before the start, `probantia.run_folder` stores the plan, the images of the
folders that the program reads and what the machine offers, and refuses a machine that offers too little, with every
reason. After the end, it stores how the program ended, what it left and what became of the folders that it read. A
manifest names all documents by their digests. The package starts no program.
`probantia run check FOLDER` compares a stored run with its documents and executes nothing. It exits 0 for a sound run
and 5 for one that is altered, unfinished or was not admitted. With the digest of the manifest it also finds a run that
was replaced as a whole.
The JSON Schema `probantia.run_record.v1` is hosted in the repository and shipped in the package. `describe` reports three
more capabilities and the schema. The timing report times the reading of a document with the image of a folder, and a
fourth fuzzer reads the documents of a run.
