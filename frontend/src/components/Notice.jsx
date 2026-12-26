
export default function Notice({
    message,
    error = false
}) {

    if (!message) {
        return null;
    }

    return (

        <div
            className={
                error
                    ? "notice notice-error"
                    : "notice"
            }
            role="status"
        >
            {message}
        </div>
    );
}
