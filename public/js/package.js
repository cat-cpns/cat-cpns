// Daftar grup paket di folder data/.
// Lawas: data/paket_lawas/paket_1 ... paket_18 (label lawas_1 ... lawas_18)
// Baru : baru/paket_1 ... paket_N           (label baru_1 ... baru_N)
// Tes  : tes                                (label tes, single: true)
// Tambahkan/naikkan `count` setelah membuat folder paket baru.
export const PACKAGE_GROUPS = [
    { label: "Lawas", folder: "data/paket_lawas", prefix: "lawas_", count: 18 },
    { label: "Baru", folder: "baru", prefix: "baru_", count: 2 },
    { label: "Tes", folder: "tes", prefix: "tes", count: 1, single: true, name: "tiu_1" },
];

/**
 * Mengisi dropdown paket secara otomatis, dikelompokkan per grup.
 */
export function initPackageDropdown() {
    const packageSelect = document.getElementById("package-selection");
    if (!packageSelect) return;

    const defaultOption = packageSelect.querySelector('option[disabled]');
    packageSelect.innerHTML = '';
    if (defaultOption) packageSelect.appendChild(defaultOption);

    for (const group of PACKAGE_GROUPS) {
        if (group.count <= 0) continue;

        const optgroup = document.createElement("optgroup");
        optgroup.label = group.label;

        if (group.single) {
            const option = document.createElement("option");
            option.value = group.folder;
            option.textContent = group.name || group.prefix;
            optgroup.appendChild(option);
        } else {
            for (let i = 1; i <= group.count; i++) {
                const option = document.createElement("option");
                option.value = `${group.folder}/paket_${i}`;
                option.textContent = `${group.prefix}${i}`;
                optgroup.appendChild(option);
            }
        }

        packageSelect.appendChild(optgroup);
    }
}
